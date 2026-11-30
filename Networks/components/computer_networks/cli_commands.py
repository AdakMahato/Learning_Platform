"""Pure CLI command engine: parsing, dispatch, and a simulated device state.

No Streamlit dependency in this module at all - every command is a plain
function taking parsed arguments and a device-state dict, returning
output lines. components.computer_networks.cli_terminal is the only Streamlit-aware layer,
calling straight into this module.

Every command deliberately reuses existing pure logic already built and
tested elsewhere in this platform, rather than re-implementing anything:

    ping        -> components.computer_networks.network_graph.NetworkModel.is_reachable
    traceroute  -> components.computer_networks.packet_forwarding_simulator.ttl_trace
    route       -> components.computer_networks.routing_fundamentals (LPM, CIDR)
    ipconfig    -> the same simulated device state ping/route also use
    nslookup    -> a small built-in zone table (this module's own data -
                   DNS itself has no existing pure-function API to reuse)
    dhcp        -> components.computer_networks.dhcp_pool / components.computer_networks.dhcp_lease
    ospf show   -> components.computer_networks.ospf_dijkstra.dijkstra_with_trace
    arp -a      -> a small built-in cache table (same rationale as nslookup)

This is a deliberately scoped subset of the platform's full simulator
catalog, not a CLI equivalent for every existing GUI tool - see this
component's own module docstring in components/cli_terminal.py for the
architectural rationale.

Scenario overrides (used by components.computer_networks.cli_challenge): every command
reads its data through a small _device_config(state)/_routing_table(state)/
_dns_zone(state)/_arp_cache(state)/_network_faults(state) helper, which
checks state for a scenario-specific override before falling back to this
module's own DEVICE_CONFIG/ROUTING_TABLE/DNS_ZONE/ARP_CACHE defaults. A
plain terminal session (components.computer_networks.cli_terminal's normal Sandbox usage)
never sets these override keys, so its behavior is completely unchanged -
only a caller that deliberately injects a scenario (a fault-diagnosis
challenge) ever sees different data.
"""

from __future__ import annotations

from typing import Any

from components.computer_networks.network_graph import NetworkModel
from components.computer_networks.routing_fundamentals import (
    ip_in_network,
    ip_to_int,
    longest_prefix_match,
    network_address,
    prefix_to_mask,
)
from components.computer_networks.packet_forwarding_simulator import ttl_trace
from components.computer_networks.ospf_dijkstra import SAMPLE_GRAPH, dijkstra_with_trace, path_to
from components.computer_networks.dhcp_pool import POOL_START, POOL_END, pool_ip_range, next_available_ip
from components.computer_networks.dhcp_lease import lease_hours_to_minutes, lease_phase_at

# --- Simulated device / network state (pure data) ---------------------
#
# These are the DEFAULTS a plain terminal session uses. A scenario can
# override any of them per-instance by setting the matching key in
# `state` (see the _device_config/_routing_table/etc. helpers below) -
# see components.computer_networks.cli_challenge for how a fault scenario actually does this.

DEVICE_CONFIG: dict[str, str] = {
    "hostname": "student-laptop",
    "ip": "192.168.1.42",
    "prefix": "24",
    "gateway": "192.168.1.1",
    "dns": "192.168.1.1",
    "mac": "AA:BB:CC:11:22:33",
}

ROUTING_TABLE: list[tuple[str, int, str, str]] = [
    ("192.168.1.0", 24, "connected", "eth0"),
    ("10.0.0.0", 30, "connected", "wan0"),
    ("0.0.0.0", 0, "10.0.0.2", "wan0"),
]

DNS_ZONE: dict[str, str] = {
    "example.com": "93.184.216.34",
    "www.example.com": "93.184.216.34",
    "campus.university.edu": "192.168.1.1",
}

ARP_CACHE: list[tuple[str, str]] = [
    ("192.168.1.1", "AA:BB:CC:00:00:FF"),
    ("192.168.1.42", "AA:BB:CC:11:22:33"),
]


def _device_config(state: dict[str, Any]) -> dict[str, str]:
    return state.get("device_config", DEVICE_CONFIG)


def _routing_table(state: dict[str, Any]) -> list[tuple[str, int, str, str]]:
    return state.get("routing_table", ROUTING_TABLE)


def _dns_zone(state: dict[str, Any]) -> dict[str, str]:
    return state.get("dns_zone", DNS_ZONE)


def _arp_cache(state: dict[str, Any]) -> list[tuple[str, str]]:
    return state.get("arp_cache", ARP_CACHE)


def _dns_reachable(state: dict[str, Any]) -> bool:
    """Whether the configured DNS server itself is reachable - a scenario
    can set state["dns_unreachable"] = True to simulate a dead/unreachable
    DNS server independent of whether individual zone entries exist.
    """
    return not state.get("dns_unreachable", False)


def _build_network_model(state: dict[str, Any]) -> NetworkModel:
    """A small network used by ping/traceroute - reuses the exact same
    NetworkModel class (and its is_reachable logic) every GUI network
    visualization in this platform is built on, not a second reachability
    implementation.

    A scenario can inject state["network_faults"] with:
      - "fail_nodes": [...] / "fail_links": [...] (node ids: "laptop"/
        "router"/"server") to make specific parts of this small topology
        unreachable.
      - "router_ip_override": the router's REAL address in the topology,
        when a scenario wants it to differ from what the device is
        (mis)configured to believe its gateway is - representing a
        genuinely wrong-gateway fault, where pinging the configured
        (wrong) gateway address finds no such device at all.
    """
    config = _device_config(state)
    dns_zone = _dns_zone(state)
    server_ip = next(iter(dns_zone.values()), "93.184.216.34")
    faults = state.get("network_faults", {})
    router_ip = faults.get("router_ip_override", config["gateway"])

    model = NetworkModel()
    model.add_node("laptop", "host", "Laptop", ip=config["ip"], mac=config["mac"])
    model.add_node("router", "router", "Router", ip=router_ip)
    model.add_node("server", "server", "Remote Server", ip=server_ip)
    model.add_link("laptop", "router")
    model.add_link("router", "server")

    for node_id in faults.get("fail_nodes", []):
        if node_id in model.graph.nodes:
            model.fail_node(node_id)
    for source, target in faults.get("fail_links", []):
        if model.graph.has_edge(source, target):
            model.fail_link(source, target)
    return model


# --- Parsing ---------------------------------------------------------


def parse_command(raw: str) -> tuple[str, list[str]]:
    """Split a raw command line into (command, args), lowercasing only
    the command word - arguments (IPs, domain names) keep their case.
    """
    parts = raw.strip().split()
    if not parts:
        return "", []
    return parts[0].lower(), parts[1:]


# --- Command handlers (pure: args + state in, output lines out) --------


def cmd_help(args: list[str], state: dict[str, Any]) -> list[str]:
    if args:
        entry = COMMANDS.get(args[0].lower())
        if entry:
            return [f"{args[0].lower()} - {entry['help']}", f"Usage: {entry['usage']}"]
        return [f"No help available for '{args[0]}' - it isn't a recognized command."]
    lines = ["Available commands:"]
    for name, entry in COMMANDS.items():
        lines.append(f"  {name:<12} {entry['help']}")
    lines.append("Type 'help <command>' for usage details on any command above.")
    return lines


def cmd_clear(args: list[str], state: dict[str, Any]) -> list[str]:
    state["_clear_requested"] = True
    return []


def cmd_history(args: list[str], state: dict[str, Any]) -> list[str]:
    history = state.get("history", [])
    if not history:
        return ["(no commands run yet)"]
    return [f"{i + 1}  {line}" for i, line in enumerate(history)]


def cmd_ipconfig(args: list[str], state: dict[str, Any]) -> list[str]:
    config = _device_config(state)
    mask = prefix_to_mask(int(config["prefix"]))
    return [
        f"Hostname . . . . . . . . : {config['hostname']}",
        f"IPv4 Address . . . . . . : {config['ip']}",
        f"Subnet Mask  . . . . . . : {mask} (/{config['prefix']})",
        f"Default Gateway  . . . . : {config['gateway']}",
        f"DNS Server . . . . . . . : {config['dns']}",
        f"Physical Address . . . . : {config['mac']}",
    ]


def cmd_ping(args: list[str], state: dict[str, Any]) -> list[str]:
    if not args:
        return ["Usage: ping <ip address>"]
    target = args[0]
    model = _build_network_model(state)
    target_node = next((n for n, d in model.graph.nodes(data=True) if d.get("ip") == target), None)
    if target_node is None:
        return [f"Ping request could not find host {target}. Please check the name and try again."]
    reachable = model.is_reachable("laptop", target_node)
    lines = [f"Pinging {target} with 32 bytes of data:"]
    if reachable:
        for _ in range(4):
            lines.append(f"Reply from {target}: bytes=32 time<1ms TTL=64")
        lines.append(f"Ping statistics for {target}: Packets: Sent = 4, Received = 4, Lost = 0 (0% loss)")
    else:
        for _ in range(4):
            lines.append("Request timed out.")
        lines.append(f"Ping statistics for {target}: Packets: Sent = 4, Received = 0, Lost = 4 (100% loss)")
    return lines


def cmd_traceroute(args: list[str], state: dict[str, Any]) -> list[str]:
    if not args:
        return ["Usage: traceroute <ip address>  (or: tracert <ip address>)"]
    target = args[0]
    model = _build_network_model(state)
    target_node = next((n for n, d in model.graph.nodes(data=True) if d.get("ip") == target), None)
    hop_names = ["router", "isp-gateway", target]
    hop_reachable = True
    if target_node is not None:
        hop_reachable = model.is_reachable("laptop", target_node)
    trace = ttl_trace(initial_ttl=len(hop_names) + 1, hop_count=len(hop_names))
    lines = [f"Tracing route to {target} over a maximum of {len(hop_names)} hops:"]
    for entry, name in zip(trace, hop_names):
        on_time = (entry["survives"] or name == target) and hop_reachable
        status = "<1 ms  <1 ms  <1 ms" if on_time else "* * * Request timed out."
        lines.append(f"  {entry['hop']}    {status}  {name}")
    lines.append("Trace complete." if hop_reachable else "Trace incomplete - destination unreachable.")
    return lines


def cmd_nslookup(args: list[str], state: dict[str, Any]) -> list[str]:
    if not args:
        return ["Usage: nslookup <domain name>"]
    config = _device_config(state)
    if not _dns_reachable(state):
        return [f"DNS request timed out.", f"    timeout was {config['dns']}", "*** Request to configured DNS server timed out."]
    domain = args[0].lower()
    ip = _dns_zone(state).get(domain)
    if ip:
        return [f"Server:  {config['dns']}", "", f"Name:    {domain}", f"Address: {ip}"]
    return [f"Server:  {config['dns']}", "", f"*** {config['dns']} can't find {domain}: Non-existent domain."]


def cmd_route(args: list[str], state: dict[str, Any]) -> list[str]:
    routing_table = _routing_table(state)
    sub = args[0].lower() if args else "print"
    if sub in ("print", "-n", "show"):
        lines = ["Destination        Prefix  Next Hop      Interface"]
        for net, plen, next_hop, iface in routing_table:
            lines.append(f"{net:<18} /{plen:<5} {next_hop:<13} {iface}")
        return lines
    if sub == "get" and len(args) > 1:
        dest = args[1]
        routes = [(net, plen) for net, plen, _, _ in routing_table]
        best = longest_prefix_match(dest, routes)
        if best is None:
            return [f"No route found for {dest}"]
        matched = next(r for r in routing_table if (r[0], r[1]) == best)
        return [f"Route to {dest}: {best[0]}/{best[1]} via {matched[2]} on {matched[3]}"]
    return ["Usage: route print | route get <ip address>"]


def cmd_arp(args: list[str], state: dict[str, Any]) -> list[str]:
    if args and args[0] == "-a":
        cache = _arp_cache(state)
        lines = ["Internet Address      Physical Address"]
        if not cache:
            lines.append("(no entries)")
        for ip, mac in cache:
            lines.append(f"{ip:<22} {mac}")
        return lines
    return ["Usage: arp -a"]


def cmd_dhcp(args: list[str], state: dict[str, Any]) -> list[str]:
    config = _device_config(state)
    sub = args[0].lower() if args else ""
    if sub == "release":
        state["dhcp_leased"] = False
        return ["DHCP lease released.", f"{config['ip']} returned to the pool."]
    if sub == "renew":
        pool = pool_ip_range(POOL_START, POOL_END)
        leased = {ip for ip in pool if ip != config["ip"]}
        new_ip = next_available_ip(pool, leased) or config["ip"]
        state["dhcp_leased"] = True
        return ["DHCP lease renewed.", f"IPv4 Address. . . . . . . : {new_ip}"]
    if sub == "status":
        elapsed = lease_hours_to_minutes(state.get("lease_elapsed_hours", 1))
        lease_minutes = lease_hours_to_minutes(8)
        phase = lease_phase_at(elapsed, lease_minutes)
        return [f"Lease state: {phase}", f"Lease obtained for {config['ip']}, 8 hour lease."]
    return ["Usage: dhcp release | dhcp renew | dhcp status"]


def cmd_ospf(args: list[str], state: dict[str, Any]) -> list[str]:
    sub = args[0].lower() if args else ""
    if sub == "neighbor":
        return [f"Neighbor ID     State   Address", *[f"{n:<15} FULL    (link-state adjacency)" for n in SAMPLE_GRAPH["A"]]]
    if sub == "route" and len(args) > 1:
        source = "A"
        destination = args[1].upper()
        if destination not in SAMPLE_GRAPH:
            return [f"Unknown router '{destination}' - this simulator's sample topology only has routers A-D."]
        distances, previous, _ = dijkstra_with_trace(SAMPLE_GRAPH, source)
        path = path_to(previous, destination)
        return [f"O    {destination}   [{distances[destination]:g}] via {' -> '.join(path)}"]
    return ["Usage: ospf neighbor | ospf route <router>  (sample topology: routers A, B, C, D)"]


COMMANDS: dict[str, dict[str, Any]] = {
    "help": {"handler": cmd_help, "help": "List available commands, or show detailed help for one command.", "usage": "help [command]"},
    "clear": {"handler": cmd_clear, "help": "Clear the terminal screen.", "usage": "clear"},
    "history": {"handler": cmd_history, "help": "Show previously run commands.", "usage": "history"},
    "ipconfig": {"handler": cmd_ipconfig, "help": "Show this device's IP configuration.", "usage": "ipconfig"},
    "ping": {"handler": cmd_ping, "help": "Test reachability to an IP address.", "usage": "ping <ip address>"},
    "traceroute": {"handler": cmd_traceroute, "help": "Trace the hop-by-hop path to a destination.", "usage": "traceroute <ip address>"},
    "tracert": {"handler": cmd_traceroute, "help": "Alias for traceroute.", "usage": "tracert <ip address>"},
    "nslookup": {"handler": cmd_nslookup, "help": "Resolve a domain name to an IP address.", "usage": "nslookup <domain>"},
    "route": {"handler": cmd_route, "help": "Show or query the routing table.", "usage": "route print | route get <ip>"},
    "arp": {"handler": cmd_arp, "help": "Show the ARP cache.", "usage": "arp -a"},
    "dhcp": {"handler": cmd_dhcp, "help": "Release, renew, or check DHCP lease status.", "usage": "dhcp release | renew | status"},
    "ospf": {"handler": cmd_ospf, "help": "Show OSPF neighbors or a computed route (sample topology).", "usage": "ospf neighbor | ospf route <router>"},
}


def run_command(raw: str, state: dict[str, Any]) -> list[str]:
    """Execute one raw command line against the given device state,
    returning the output lines. Unknown commands return a helpful
    message rather than raising.
    """
    command, args = parse_command(raw)
    if not command:
        return []
    entry = COMMANDS.get(command)
    if entry is None:
        return [f"'{command}' is not recognized as an internal command. Type 'help' for a list of available commands."]
    return entry["handler"](args, state)