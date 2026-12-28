# Field timing

How long the native core takes per field on a host, measured with one command.

## What it measures

The time to advance one field of the Vector Relay DOL under its committed input
tape and to read the latched frame.

## Run it

From the repository root:

```sh
python3 -I tools/field_time.py
```

## Native x86-64 Linux

No figure yet: unmeasured.

## Steam Deck

No figure yet: unmeasured.

## Host classes

The command derives the class of the host it runs on; it cannot be set.

## Results

| Host | CPU | Build (commit, inputs digest, compiler) | DOL | p50 ms | p95 ms | p99 ms | max ms | over budget | Run |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Native x86-64 Linux | unmeasured | unmeasured | unmeasured | unmeasured | unmeasured | unmeasured | unmeasured | unmeasured | unmeasured |
| Steam Deck | unmeasured | unmeasured | unmeasured | unmeasured | unmeasured | unmeasured | unmeasured | unmeasured | unmeasured |

## Limits

A figure holds only for the host, build and DOL its record names.
