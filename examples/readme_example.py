import numpy as np

from cellnav import GeometryTransformer, SurfaceGraph
from cellnav.generators import generate_sphere

np.random.seed(42)
cloud = generate_sphere(center=(0, 0, 0), radius=1.0, num_points=500)

tool = GeometryTransformer()
mesh = tool.convex_hull_from(cloud)
wireframe = tool.mesh_to_wireframe(mesh)
graph = SurfaceGraph.from_wireframe(wireframe)

if not graph.is_connected():
    raise ValueError("The surface graph contains disconnected components.")

source = int(graph.get_closest_node((-1.0, 0.0, 0.0)))
target = int(graph.get_closest_node((1.0, 0.0, 0.0)))
path_nodes = list(graph.get_shortest_path(source=source, target=target))
surface_distance = graph.get_shortest_distance(source=source, target=target)

vertices = graph.get_vertices()
path_xyz = vertices[path_nodes]
straight_distance = np.linalg.norm(vertices[source] - vertices[target])

print(f"Graph: {graph.graph.num_nodes()} nodes, {graph.graph.num_edges()} edges")
print(f"Path: {len(path_nodes)} vertices")
print(f"Graph-path distance: {surface_distance:.3f}")
print(f"Straight-line distance: {straight_distance:.3f}")
