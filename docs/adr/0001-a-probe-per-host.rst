1. A probe per host
===================

Accepted, 2026-12-19.

Context: tarapulse federated every project's Prometheus, so it had to know
each project and how to reach its host.

Decision: each host runs taraprobe, which scrapes the host, federates its
projects and labels every series with ``host``. tarapulse federates only the
probes. Projects that differ by host use ``compose.<host>.yml``; the others
keep ``compose.prod.yml``.

Consequences: a new project only changes its host's probe. Hosts are told
apart by ``host``, not ``instance``. Series reach tarapulse up to two scrape
intervals later, and a down probe hides its whole host.
