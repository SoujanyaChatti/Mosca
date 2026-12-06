// exposure.cypher — Q1: Mosca exposure per data asset, y computed from the graph.
// For each asset d: unsafe hops = flows over connections that are not PQ-safe.
// y(hop) = longest remaining REQUIRES chain (sum of effort_years) behind any task blocking it.
// y(d) = max over unsafe hops; exposure = x + y - z (only when d has an unsafe hop).
// Inputs: $z (years until CRQC), $scale (effort multiplier, 1.0 normally),
//         $truth (true: a task counts as remaining unless applied; false: unless status 'done').
// Outputs: asset, x, y, exposure, hop that set y, task chain, unsafe/total hop counts, flow provenance.
MATCH (d:DataAsset)-[f:FLOWS_OVER]->(c:Connection)
WITH d, count(c) AS total_hops, collect(DISTINCT f.prov) AS flow_prov
MATCH (d)-[f:FLOWS_OVER]->(c:Connection)
WITH d, total_hops, flow_prov, f, c, c.state <> 'pq' AS unsafe
OPTIONAL MATCH (c)-[:BLOCKED_BY]->(t:Task)
WHERE unsafe AND (CASE WHEN $truth THEN NOT coalesce(t.applied, false) ELSE t.status <> 'done' END)
OPTIONAL MATCH p = (t)-[:REQUIRES*0..]->(leaf:Task) WHERE NOT (leaf)-[:REQUIRES]->()
WITH d, total_hops, flow_prov, f, c, unsafe, p,
     coalesce(reduce(s = 0.0, n IN nodes(p) |
        s + CASE WHEN (CASE WHEN $truth THEN coalesce(n.applied, false) ELSE n.status = 'done' END)
                 THEN 0.0 ELSE n.effort_years * $scale END), 0.0) AS y
ORDER BY y DESC, c.id
WITH d, total_hops, flow_prov,
     collect(CASE WHEN unsafe THEN {y: y, hop: c.id, hop_no: f.hop, state: c.state,
        chain: [n IN coalesce(nodes(p), []) WHERE NOT (CASE WHEN $truth THEN coalesce(n.applied, false) ELSE n.status = 'done' END) | n.id]} END) AS opts
WITH d, total_hops, flow_prov, opts, [o IN opts WHERE o IS NOT NULL] AS u
WITH d, total_hops, flow_prov, u, CASE WHEN size(u) = 0 THEN null ELSE u[0] END AS worst
RETURN d.name AS asset, d.x_years AS x,
       CASE WHEN worst IS NULL THEN 0.0 ELSE worst.y END AS y,
       CASE WHEN worst IS NULL THEN null ELSE d.x_years + worst.y - $z END AS exposure,
       worst.hop AS hop, worst.state AS hop_state, worst.chain AS chain,
       size(reduce(acc = [], o IN u | CASE WHEN o.hop IN acc THEN acc ELSE acc + o.hop END)) AS unsafe_hops,
       total_hops, flow_prov
ORDER BY coalesce(exposure, -1000.0) DESC, asset
