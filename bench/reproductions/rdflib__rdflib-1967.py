from rdflib import RDF, BNode, Graph, Literal, Namespace
from rdflib.collection import Collection

EX = Namespace("http://example.org/")


def test_select_all_items_of_long_list() -> None:
    """A property path over a long RDF list yields every item of the list."""
    size = 2000
    graph = Graph()
    nodes = [EX.list] + [BNode() for _ in range(size - 1)]
    for index, node in enumerate(nodes):
        rest = nodes[index + 1] if index + 1 < size else RDF.nil
        graph.add((node, RDF.first, Literal(index)))
        graph.add((node, RDF.rest, rest))

    # The list itself is well-formed.
    assert len(Collection(graph, EX.list)) == size

    result = graph.query(
        "SELECT ?item WHERE { ex:list rdf:rest*/rdf:first ?item . }",
        initNs={"ex": EX, "rdf": RDF},
    )

    assert sorted(row[0].toPython() for row in result) == list(range(size))
