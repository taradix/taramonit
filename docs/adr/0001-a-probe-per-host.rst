1. A probe per host
===================

Date: 2026-12-19

Status
------

Accepted.

Context
-------

Each project has its own Prometheus, which knows its own services. tarapulse
federated every one of them, so it had to know every project, on every host,
and how to reach it: Docker networks on bender, the LAN for nibbler, the
internet for morbo. It also scraped bender's node and containers itself, while
tarachat scraped nibbler's, and only bender's tararchive was federated, so the
backups received by nibbler and morbo weren't checked.

Decision
--------

Every host runs taraprobe: a Prometheus that scrapes the host's node and
containers, federates the projects on that host, and labels every series with
``host``. tarapulse federates the probes only, and keeps what watches from
outside: the blackbox probes, the alerts and the dashboards.

Projects whose compose differs by host, like taraprobe, have a
``compose.<host>.yml`` per host. Projects that are the same wherever they run
keep ``compose.prod.yml``.

Consequences
------------

- A new project on a host is federated by that host's probe, so tarapulse
  doesn't change.
- A new host needs a probe, and one job in tarapulse.
- Every host's series are distinct by ``host``, not ``instance``: the probes
  all scrape ``taraprobe-node-exporter:9100``, so dashboards and alerts about
  hosts select by ``host``.
- Series go through two federations, so they're up to two scrape intervals
  older in tarapulse.
- A probe that's down hides its whole host, as ``up`` of its federate job.
