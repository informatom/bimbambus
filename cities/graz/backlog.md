# Backlog: Graz

Open items for Graz's maps, as of 2026-12-20. Items for every city are in [../../backlog.md](../../backlog.md). Background and decisions are in [CLAUDE.md](CLAUDE.md). Remove items when they're done.

- **Line E1** (user, 2026-12-20: Hilmteich – Mariatrost, where line 1 ends now; see CLAUDE.md, `SHORTENED`): not drawn. Overpass found no bus route relation with a ref starting with "E" in Graz (several tries, 2026-12-20); either OSM has none or the server kept failing. Check on openstreetmap.org whether it exists; if it does, add it to the `buses` pattern in `fetch_osm.py` and to `BUS_NAME`, fetch `bus_routes` again (4.3 MB) and rebuild `s-tram-bus-graz-a1`.
- **The data date** of the bus map says "OpenStreetMap vom 19. 12. 2026", though `bus_routes` was fetched on the 20th. No problem (user: a fun project, not a map for real stops); it's typed by hand (`LEGEND_STAND` in `CITIES["graz"]`).
