"""Optional supplied-graph retrieval. Importing the planner needs no graph SDK."""

SOURCES = {
    "kb": "structured_graph_passive",
    "graphrag": "graphrag_local_byog_2.7.0_v3",
    "hipporag2": "hipporag2_supplied_graph_v1",
}
GRAPH_VARIANTS = ("graphrag", "hipporag2")
PORTS = {"graphrag": 8320, "hipporag2": 8321}
PHASES = ("development", "enemy", "ordering")
