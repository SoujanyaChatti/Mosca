// store_summary.cypher — node counts by label for the rebuild summary.
// Inputs: none. Outputs: label, n.
MATCH (n) UNWIND labels(n) AS label RETURN label, count(*) AS n ORDER BY label
