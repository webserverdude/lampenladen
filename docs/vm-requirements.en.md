# VM requirements

*[Deutsche Version](vm-requirements.de.md)*

| | Minimum | Recommended |
|---|---|---|
| Purpose | Run the shop and the scenarios | Also build and run the full test suite comfortably |
| vCPUs | 2 | 4 |
| Memory | 2 GB | 4 GB |
| Disk | 15 GB | 25 GB |

These sizes are for the whole VM, including Ubuntu Server. They add headroom to
the measured values below. **The minimum has not been tested on a VM of exactly
that size.**

## How the values were measured

The measurements ran in December 2026 on a VM with 4 vCPUs, 9 GB of memory, a
2 GB swap file and a 30 GB disk, running Ubuntu 26.04.1.

- **Memory in use** is the VM's total memory minus its available memory, read
  four times per second. Swap was not used.
- **CPU** is the average load across all 4 vCPUs.
- **Container memory** comes from the kernel's counters for each container,
  without file cache that can be freed.
- The attack scripts ran on the same VM, so their load is included. So are about
  0.2 GB of memory for a development tool that is not part of the shop.
- Scenario 06 was measured twice, everything else once.
- The base images were already on the VM. Downloading and unpacking them, and
  running `setup-host.sh`, were not measured.

## Memory and CPU

| Phase | Peak memory in use | Average CPU | Duration |
|---|---|---|---|
| No containers | 0.7 GB | 2% | – |
| Shop idle | 0.8 GB | 2% | – |
| Scenario 06 | 0.9 GB | 52 to 61% | 18 to 40 seconds |
| Scenario 08, script with 10 logins | 0.9 GB | 24% | 1 second |
| Scenario 08, full Postman list with 384 logins, 8 in parallel | 1.1 GB | 99% | 16 seconds |
| Image build without cache | 0.9 GB | 28% | 5 seconds |
| Full test suite, up to 4 test files in parallel | 1.6 GB | 67% | 58 seconds |

With 2 vCPUs, expect scenarios 06 and 08 to take longer.

## Memory per container

`compose.yaml` sets a memory limit for each container. Together they may use up
to 1 GB.

| Container | Limit | Idle | Highest measured |
|---|---|---|---|
| `gateway` | 256 MB | 11 MB | 19 MB (scenario 06) |
| `app` | 512 MB | 77 MB | 319 MB (scenario 08, full list) |
| `mock-internal` | 256 MB | 32 MB | 32 MB |

The `app` container needs the most memory during logins, because each password
check takes about 32 MB.

## Disk

| Part | Size |
|---|---|
| Ubuntu and installed packages | about 3.4 GB |
| Swap file | 2 GB |
| Docker images | 0.3 GB |
| Docker build cache | 0.1 GB |
| Database volume | below 0.1 MB |
| This repository, including its history | about 4 MB |
| **Total in use on the root file system** | **6.1 GB** |

The total also includes files in the user's home directory that are not part of
the shop. A separate 2 GB `/boot` partition comes on top.
