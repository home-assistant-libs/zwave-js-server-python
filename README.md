# zwave-js-server-python

Python library for communicating with [zwave-js-server](https://github.com/zwave-js/zwave-js-server/). Goal for this library is to replicate the structure and the events of Z-Wave JS 1:1. So it has a `Driver`, `Controller` and `Node` classes.

## Setup development environment

To setup your development environment, run `scripts/setup`, which will install all requirements and set up pre-commit checks.

## Trying it out

```shell
python3 -m zwave_js_server ws://localhost:3000
```

Or get the version of the server

```shell
python3 -m zwave_js_server ws://localhost:3000 --server-version
```

Or dump the state. Optionally add `--event-timeout 5` if you want to listen 5 seconds extra for events.

```shell
python3 -m zwave_js_server ws://localhost:3000 --dump-state
```

## Example

A minimal program that reads a value from a device, polls the device for the
current value and prints every update:

```python
import asyncio

import aiohttp

from zwave_js_server.client import Client
from zwave_js_server.exceptions import FailedCommand

NODE_ID = 5
# The current value of a Binary Switch (CC 37) on the root endpoint
VALUE_ID = f"{NODE_ID}-37-0-currentValue"


async def main() -> None:
    async with (
        aiohttp.ClientSession() as session,
        Client("ws://localhost:3000", session) as client,
    ):
        driver_ready = asyncio.Event()
        # listen() loads the network state into client.driver, then keeps it
        # up to date from server events until the connection closes
        listen_task = asyncio.create_task(client.listen(driver_ready))
        await driver_ready.wait()
        assert client.driver

        node = client.driver.controller.nodes[NODE_ID]
        value = node.values[VALUE_ID]
        print(f"{value.property_name} is {value.value}")

        # Values update when the device reports a change
        node.on("value updated", lambda event: print(event["value"].value))

        # Ask the device for the current value. The result arrives as a
        # value updated event
        try:
            await node.async_poll_value(value)
        except FailedCommand as err:
            print("Polling failed with", err.error_code)

        await listen_task


asyncio.run(main())
```

## Sending commands

The models (`client.driver`, `driver.controller`, `node`, ...) wrap most
commands in `async_` methods, but you can also send a command directly:

```python
from zwave_js_server.exceptions import FailedCommand

try:
    result = await client.async_send_command({"command": "driver.get_log_config"})
except FailedCommand as err:
    print("Command failed with", err.error_code)
```

## Access control

Schema 48 adds typed access-control helpers exposed via the `AccessControlAPI`
wrapper:

- `node.access_control`: shortcut for the root endpoint API.
- `endpoint.access_control`: API for a specific endpoint.
- Call `await endpoint.access_control.is_supported()` before using other
  methods.
- Credential payloads accept `str | bytes`; binary credentials are converted to
  the websocket Buffer transport shape internally.

## Endpoint groups

Schema 51 exposes the endpoint groups defined in a device's config file. They
semantically group the endpoints of a device, like the individual clamps of a
multi-clamp energy meter:

- `node.endpoint_groups`: dict of `EndpointGroup` by group ID, empty if the
  device config defines none.
- `EndpointGroup.endpoints`: the endpoints of the group that exist on the node.
  `EndpointGroup.endpoint_indices` also contains indices the node does not have.
- `EndpointGroup.is_main_device`: whether the group represents the device as a
  whole.
- `endpoint.endpoint_group` / `node.get_endpoint_group(index)`: the group an
  endpoint belongs to, or `None` if it is ungrouped.
