"""Convert declared rules to the OCI API shape and diff them against an NSG."""
from __future__ import annotations

import ipaddress
from typing import Any

from ansible.errors import AnsibleFilterError

PROTOCOLS = {"icmp": "1", "tcp": "6", "udp": "17", "icmpv6": "58", "all": "all"}


def _port_range(value: Any) -> dict[str, int]:
    low, _, high = str(value).partition("-")
    try:
        first, last = int(low), int(high or low)
    except ValueError as exc:
        raise AnsibleFilterError(f"invalid port {value!r}") from exc
    if not 1 <= first <= last <= 65535:
        raise AnsibleFilterError(f"invalid port range {value!r}")
    return {"min": first, "max": last}


def _to_oci(rule: dict) -> dict:
    direction = str(rule["direction"]).upper()
    name = str(rule["protocol"]).lower()
    side = "source" if direction == "INGRESS" else "destination"
    try:
        cidr = str(ipaddress.ip_network(str(rule["cidr"])))
    except ValueError as exc:
        raise AnsibleFilterError(f"invalid CIDR {rule['cidr']!r}: {exc}") from exc

    result = {
        "direction": direction,
        "protocol": PROTOCOLS[name],
        side: cidr,
        f"{side}_type": "CIDR_BLOCK",
        "is_stateless": bool(rule.get("stateless", False)),
    }
    if rule.get("description"):
        result["description"] = str(rule["description"])

    if name in ("tcp", "udp"):
        if rule.get("port") in (None, ""):
            raise AnsibleFilterError(f"{name} rules need a port: {dict(rule)}")
        result[f"{name}_options"] = {"destination_port_range": _port_range(rule["port"])}
    elif rule.get("port") not in (None, ""):
        raise AnsibleFilterError(f"port is only valid for tcp/udp: {dict(rule)}")
    elif name in ("icmp", "icmpv6"):
        if rule.get("icmp_type") is None:
            raise AnsibleFilterError(f"{name} rules need icmp_type: {dict(rule)}")
        options = {"type": int(rule["icmp_type"])}
        if rule.get("icmp_code") is not None:
            options["code"] = int(rule["icmp_code"])
        result["icmp_options"] = options
    return result


def _key(rule: dict) -> tuple:
    """Identity of a rule: everything that affects traffic (not id or description)."""
    side = "source" if rule["direction"] == "INGRESS" else "destination"
    peer_type = rule.get(f"{side}_type") or "CIDR_BLOCK"
    peer = rule.get(side)
    if peer_type == "CIDR_BLOCK":
        peer = str(ipaddress.ip_network(peer, strict=False))
    l4 = rule.get("tcp_options") or rule.get("udp_options") or {}
    ports = []
    for field in ("destination_port_range", "source_port_range"):
        span = l4.get(field) or {}
        ports.append((span.get("min"), span.get("max")))
    icmp = rule.get("icmp_options") or {}
    return (
        rule["direction"], str(rule["protocol"]), peer_type, peer,
        bool(rule.get("is_stateless")), *ports, icmp.get("type"), icmp.get("code"),
    )


def oci_nsg_plan(current: list, declared: list) -> dict:
    """Return rules to add, and existing rules that are undeclared or duplicated."""
    wanted = {}
    for rule in declared or []:
        converted = _to_oci(rule)
        wanted[_key(converted)] = converted

    found: set = set()
    stale = []
    for rule in current or []:
        key = _key(rule)
        if key in wanted and key not in found:
            found.add(key)
        else:
            stale.append(rule)

    return {"add": [r for k, r in wanted.items() if k not in found], "stale": stale}


class FilterModule:
    def filters(self):
        return {"oci_nsg_plan": oci_nsg_plan}
