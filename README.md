# cellnav

**Reconstruct 3D surfaces from point clouds and measure distances along them.**

CellNav is a Python toolkit for working with point clouds, surface meshes, and
spatial graphs. Built on [Open3D](https://www.open3d.org/) and
[rustworkx](https://www.rustworkx.org/), it connects surface reconstruction with
shortest-path analysis through a common set of geometry objects.

Use it to explore cell-surface geometry, compare straight-line and surface-path
distances, or develop workflows with synthetic 3D data. Its shortest-path
distances are measured along graph edges: they approximate surface geodesics,
with accuracy determined by the reconstructed geometry and graph connectivity.

[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue)](https://www.python.org/)
[![PyPI](https://img.shields.io/pypi/v/cellnav)](https://pypi.org/project/cellnav/)
[![License: Apache 2.0](https://img.shields.io/badge/license-Apache%202.0-blue)](LICENSE)

[Installation](#installation) · [Quick start](#quick-start) ·
[Working with your data](#working-with-your-data) ·
[Surface reconstruction](#surface-reconstruction) ·
[Saving results](#saving-results) · [Notebooks](#notebooks) ·
[Development](#development) · [License](#license)

## What you can do

- Load XYZ coordinates or PLY files and work with Open3D-style geometry objects.
- Reconstruct convex hulls, alpha shapes, and ball-pivoting meshes; inspect,
  clean, and repair the resulting surfaces.
- Sample points from meshes and construct graphs from mesh edges or spatial
  neighborhoods.
- Query shortest paths and distances, inspect connectivity, and precompute
  distances for repeated queries.
- Visualize surfaces and trajectories, generate synthetic point clouds, and
  save geometries and graphs for later analysis.

## Installation

Install the published package from PyPI:

```sh
python -m pip install cellnav
```

Or add it to an existing uv project:

```sh
uv add cellnav
```

The PyPI release can lag behind the repository. The examples below follow the
current source; use the source installation when following this README alongside the repository notebooks. The current source requires **Python 3.12–3.14**. Python 3.12 is the repository's
development target

### Install from source with uv

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then run:

```sh
git clone https://github.com/Zatyrus/cellnav.git
cd cellnav
uv sync --locked
```

This creates `.venv`, installs CellNav in editable mode, and installs the default
development dependencies using `uv.lock`. uv uses the Python version recorded
in `.python-version` and can download it if needed. No manual environment
activation is required.

Check that the public API imports successfully:

```sh
uv run --locked python -c "from cellnav import GeometryTransformer, PointCloud, SurfaceGraph; print('CellNav is ready')"
```

## Quick start

This complete [example](examples/readme_example.py) generates a sphere, constructs its convex hull, converts
the mesh edges into a graph, and finds a path between vertices near opposite
sides. It does not open a window or require an input file.

It is saved as `readme_example.py` in the repository root:

```python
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
```

Run it with:

```sh
uv run --locked python examples/readme_example.py
```

`path_nodes` contains graph vertex indices in traversal order; `path_xyz` contains
their XYZ coordinates. `get_closest_node()` selects the nearest existing vertex,
so the calculation is between those vertices rather than the exact query
coordinates. The default uncached queries use Dijkstra's algorithm with
Euclidean edge lengths as weights.

The following examples continue from the variables created above unless stated
otherwise. Save them in a notebook or script and run them after the quick-start example to avoid repeating the geometry construction.

### View the surface and path

On a computer with a graphical desktop and OpenGL support, append:

```python
from cellnav.visualization import shortest_path_interactive

cloud.paint_uniform_color([0.2, 0.7, 0.2])
mesh.paint_uniform_color([0.8, 0.3, 0.3])
mesh.visualize_with(cloud)

shortest_path_interactive(graph, source=source, target=target, scalebar=0.5)
```

Close the first window to continue to the path view. `scalebar` adds a coordinate
frame whose axis length uses the same units as your coordinates. These calls
open native Open3D windows; they do not produce inline notebook plots. Omit them
when running the numerical workflow on a headless machine.

## Working with your data

CellNav expects coordinates as an **`(N, 3)` array**, with one `[x, y, z]` row per
point. Use finite numeric values and consistent units along all three axes.
Distances have the coordinate units, surface areas their square, and volumes
their cube. Convert anisotropic voxel indices to physical coordinates before
measuring geometry.

To load an existing NumPy file containing XYZ coordinates:

```python
import numpy as np
from cellnav import PointCloud

coordinates = np.load("points.npy")  # Your array, with shape (N, 3).
input_cloud = PointCloud.from_numpy(coordinates)
```

For a PLY point cloud, use:

```python
from cellnav import PointCloud

input_cloud = PointCloud.from_ply("points.ply")
```

Use `SurfaceMesh.from_ply("surface.ply")` for a triangle mesh. Existing Open3D
objects can be wrapped with the corresponding class's `from_o3d()` method, and
the wrapped object remains accessible through `.geometry`.

Provide explicit file paths in scripts and notebooks. CellNav currently enables
its optional file-dialog fallback only on Windows.

### Main geometry objects

| Object | Role |
| --- | --- |
| `PointCloud` | XYZ samples, colors, neighborhood searches, filtering, and point-cloud measurements |
| `SurfaceMesh` | Triangle surface, area and volume measurements, mesh cleanup and repair |
| `SurfaceWireframe` | Vertices and line segments defining connectivity |
| `UniqueSurfaceWireframe` | Wireframe with duplicate edges removed |
| `SurfaceGraph` | Weighted rustworkx graph with path queries, connectivity checks, and optional distance/path caches |
| `GeometryTransformer` | Conversion, reconstruction, and resampling methods connecting these representations |

## Surface reconstruction

A convex hull is convenient for the sphere example, but it bridges concavities
and openings. Select a reconstruction method that represents the geometry you
intend to measure.

| Method on `GeometryTransformer` | Use and requirements |
| --- | --- |
| `convex_hull_from(cloud)` | Convex envelope of the points; appropriate when concavities do not need to be retained |
| `concave_hull_from(cloud, alpha=...)` | Alpha-shape reconstruction; tune `alpha` to the coordinate scale and sampling density |
| `watertight_concave_hull_from(cloud, alpha=...)` | Iterative reconstruction and repair; can raise `ValueError` if it cannot produce a watertight mesh |
| `ball_pivoting_mesh_from(cloud, radii=[...])` | Ball-pivoting reconstruction; requires point normals and suitable ball radii |

For example, reconstruct an alpha shape from a slightly noisy version of the
quick-start sphere:

```python
from cellnav.generators import add_gaussian_noise

noisy_cloud = add_gaussian_noise(cloud, sigma=0.02)
concave_mesh = tool.concave_hull_from(noisy_cloud, alpha=0.4)

print(f"Triangles: {len(concave_mesh.triangles)}")
print(f"Watertight: {concave_mesh.check_watertight()}")
```

This parameter choice is illustrative, not a universal setting, and the result
need not be watertight. Smaller alpha values can expose more detail while also
producing holes or disconnected pieces. Inspect the result before computing
paths or volumes. See Open3D's
[surface reconstruction guide](https://www.open3d.org/docs/release/tutorial/geometry/surface_reconstruction.html)
for the underlying algorithms.

`SurfaceMesh` provides `clean_mesh()`, `repair_mesh()`, `clean_and_cluster()`, and
`make_watertight()`. These operate in place by default; pass `inplace=False` to
request a separate mesh. Clustering retains the largest component, and repair
can fill holes or remove components. Check that these changes preserve the
structures relevant to your analysis. Use `check_watertight()` before requesting
`get_volume()`.

### Resample a surface and build a neighborhood graph

You can also sample a mesh and connect nearby samples:

```python
import open3d as o3d

o3d.utility.random.seed(42)
samples = tool.sample_poisson_disk_from(mesh, num_points=1000)
sampled_graph = SurfaceGraph.from_point_cloud(samples, k=8)

print(f"Connected components: {sampled_graph.number_of_connected_components()}")
```

Poisson-disk sampling spreads samples more evenly by discouraging very close
neighbors. `sample_uniformly_from()` instead samples randomly over triangle
area. To construct connectivity explicitly, use `kNN_wireframe_from()` or
`radiusNN_wireframe_from()`, then `SurfaceGraph.from_wireframe()`.

Neighborhood edges are based on proximity in 3D space. They can bridge nearby
folds or opposite sides of a thin structure. Increasing `k` may improve
connectivity while also introducing shortcuts. Mesh-edge graphs follow the
chosen mesh connectivity, but their paths remain restricted to its edges.

## Interpreting path distances

- **Validate the surface.** Missing regions, spurious connections, noise, and
  repair choices all affect the geometry being measured.
- **Check connectivity.** Use `is_connected()` and
  `number_of_connected_components()` before querying routes. A disconnected
  graph does not provide a path between every pair of vertices.
- **Check resolution.** Compare results across mesh resolutions or sampling
  densities. A shortest graph path is not an exact continuous geodesic across
  triangle interiors.
- **Keep units consistent.** The library does not assign physical units or
  infer microscope calibration from the coordinate values.

For repeated queries on a small graph, precompute distances:

```python
graph.dijkstra_shortest_distance_global()
cached_distance = graph.get_shortest_distance(source=source, target=target)
print(f"Cached graph-path distance: {cached_distance:.3f}")
```

This populates the distance lookup table used by subsequent queries. All-pairs
results can grow quadratically with the number of vertices; use on-demand
queries when you need only a few routes. Rebuild the graph and any cached results
after changing the geometry or connectivity.

## Saving results

Save geometry as PLY, the surface graph as NPZ, and the selected path as CSV:

```python
from pathlib import Path
from cellnav import SurfaceGraph

output = Path("results")
output.mkdir(exist_ok=True)

cloud.save(str(output / "points.ply"))
mesh.save(str(output / "surface.ply"))
graph.save(str(output / "surface_graph.npz"), compress=True)
np.savetxt(output / "path.csv", path_xyz, delimiter=",", header="x,y,z", comments="")

restored_graph = SurfaceGraph.from_npz(str(output / "surface_graph.npz"))
restored_distance = restored_graph.get_shortest_distance(source, target)
print(f"Reloaded graph-path distance: {restored_distance:.3f}")
```

The NPZ archive stores the graph geometry, edge lengths, and available cached
results. It uses Python object serialization; load these archives only from
trusted sources. Create the destination directory before saving.

## Trajectory visualization

Trajectory rendering also works independently of surface reconstruction. This
standalone example displays a synthetic random walk colored by step number:

```python
import numpy as np
from cellnav.visualization import draw_3d_path

rng = np.random.default_rng(42)
trajectory = np.cumsum(rng.normal(size=(100, 3)), axis=0)
steps = np.arange(len(trajectory))

draw_3d_path(
    path=trajectory,
    color=steps,
    cmap="viridis",
    scalebar=2.0,
    size=3.0,
    draw_faces=False,
)
```

This opens an Open3D window. Use `draw_3d_dataset()` for multiple paths, supplying
one array of color values per path. Synthetic generators also include cubes,
ellipsoids, cylinders, hollow cylinders, Gaussian blobs, and Gaussian coronas.

## Notebooks

| Notebook | Topics |
| --- | --- |
| [Hollow cylinder pathfinding](tutorials/hollow_cylinder_pathfinding.ipynb) | Noisy point clouds, reconstruction, resampling, neighborhood graphs, pathfinding, and graph persistence |
| [3D path visualization](tutorials/3d_path_visualization.ipynb) | Single trajectories and collections of paths colored by step |

From the repository root, launch JupyterLab with:

```sh
uv run --locked --group notebook --with jupyterlab jupyter lab tutorials
```

The `notebook` dependency group provides the kernel and widgets; `--with`
supplies JupyterLab for this command without adding it to the project. Open3D
visualization cells still require a graphical desktop. In an editor such as
VS Code, select the kernel associated with the project's `.venv`.

The hollow-cylinder notebook uses substantially more points than the quick
start. Reduce its point and sample counts while experimenting, and replace its
example save paths with existing directories on your machine.

### Repository layout

| Location | Contents |
| --- | --- |
| `src/cellnav/core/containers/` | Shared geometry behavior and path containers |
| `src/cellnav/core/framework/` | Point clouds, meshes, wireframes, and surface graphs |
| `src/cellnav/core/helpers/` | Reconstruction and visualization helpers |
| `src/cellnav/generators/` | Synthetic geometries and noise |
| `src/cellnav/util/` | Geometry transformations, distance helpers, and path construction |
| `src/cellnav/visualization/` | Geometry, trajectory, and graph plotting functions |
| `tutorials/` | Example notebooks |
|`examples/`| Example scripts |

Contributions and bug reports are welcome through
[issues](https://github.com/Zatyrus/cellnav/issues) and pull requests. Include a
small reproducible example, package versions, operating system, and the relevant
reconstruction or graph parameters.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Open3D cannot be installed | Use a supported Python/platform combination with an available Open3D wheel; Python 3.12 matches the development target |
| No visualization window appears | Run in a graphical desktop with OpenGL support; omit interactive calls for headless numerical work |
| Loading a file fails | Supply an existing path explicitly; distinguish point-cloud PLY files from triangle-mesh PLY files |
| Reconstruction is empty or fragmented | Check input dimensionality, sampling density, coordinate scale, and `alpha` or neighborhood parameters |
| A path query fails or takes an implausible shortcut | Check graph components, endpoint indices, mesh topology, and neighborhood edges crossing nearby surfaces |

## License

CellNav is licensed under the [Apache License 2.0](LICENSE).
