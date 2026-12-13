"""Convert a gateway deployment into validated per-route CLI arguments."""


def _route_value(key, value):
    if not isinstance(value, str) or not value or value.startswith("-"):
        raise ValueError(f"{key} requires a nonempty route value")
    return value


def _qos_arguments(qos):
    words = []
    if not isinstance(qos, dict) or qos.keys() - {"depth", "input_reliability", "output_reliability"}:
        raise ValueError("qos accepts depth, input_reliability and output_reliability")
    for key, value in qos.items():
        if key == "depth":
            if type(value) is not int or value < 1:
                raise ValueError("qos.depth requires a positive integer")
        elif not isinstance(value, str):
            raise ValueError(f"qos.{key} requires a reliability name")
        words.append(f"--{key.replace('_', '-')}={value}")
    return words


def configured_routes(config):
    """Accept only the deployment schema, including for a single fixed topic."""
    if not isinstance(config, dict):
        raise ValueError("expected a JSON deployment object with dynamic_discovery")
    if type(config.get("dynamic_discovery")) is not bool:
        raise ValueError("dynamic_discovery requires an explicit true or false")
    unknown = config.keys() - {"dynamic_discovery", "discovery_namespace", "exports", "imports", "network_rmw", "heaphook", "qos"}
    if unknown:
        raise ValueError(f"unknown deployment fields: {sorted(unknown)}")
    network = _route_value("network_rmw", config.get("network_rmw"))
    hook = _route_value("heaphook", config.get("heaphook"))
    base_qos = config.get("qos", {})
    # Discovery-only deployments have no fixed route to validate the defaults.
    _qos_arguments(base_qos)
    namespace = config.get("discovery_namespace", "/")
    if not isinstance(namespace, str) or not namespace.startswith("/") or "//" in namespace:
        raise ValueError("discovery_namespace must be an absolute ROS namespace")
    routes = []
    for direction, remap_key in (("export", "remap_to"), ("import", "remap_from")):
        entries = config.get(direction+"s", [])
        if not isinstance(entries, list):
            raise ValueError(f"{direction}s must be an array of topics")
        for index, entry in enumerate(entries):
            if not isinstance(entry, dict) or "topic" not in entry:
                raise ValueError(f"{direction}s[{index}] must be an object with a topic field")
            unknown = entry.keys() - {"topic", remap_key, "type", "always_on", "qos"}
            if unknown:
                raise ValueError(f"unknown {direction} fields: {sorted(unknown)}")
            qos = entry.get("qos", {})
            if not isinstance(qos, dict):
                raise ValueError("route qos must be an object")
            local = _route_value("topic", entry["topic"])
            remote = _route_value(remap_key, entry.get(remap_key, local))
            source, destination = (local, remote) if direction == "export" else (remote, local)
            msg_type = _route_value("type", entry.get("type", "?"))
            words = [direction, msg_type, source, destination,
                     "--heaphook=" + hook, "--network-rmw=" + network]
            always_on = entry.get("always_on", False)
            if not isinstance(always_on, bool):
                raise ValueError("always_on requires a boolean")
            if always_on:
                words.append("--always-on")
            words.extend(_qos_arguments({**base_qos, **qos}))
            routes.append(words)
    if not routes and not config["dynamic_discovery"]:
        raise ValueError("configure at least one export or import")
    return routes
