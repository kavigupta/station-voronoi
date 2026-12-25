import numpy as np
import shapely

from station_voronoi import assign


def test_tracts_mostly_within_radius_are_eligible_at_their_closest_distance():
    # 0.009 degrees is about 1 km at the equator; both tracts start 1 km east of the station
    near = shapely.box(0.009, -0.0005, 0.0099, 0.0005)
    far = shapely.box(0.009, -0.0005, 0.018, 0.0005)
    distances = assign.eligible_distances(np.array([near, far]), np.array([0.0]), np.array([0.0]))
    assert list(distances) == [(0, 0)]
    assert abs(distances[0, 0] - 1001) < 5


def test_closest_wins_weight_breaks_ties_and_cut_off_tracts_move():
    # tracts in a row 0-1-2-3; station 0 owns tract 0, station 1 owns tract 3
    edges = [(0, 1), (1, 2), (2, 3)]
    own = np.array([0, 3])
    distances = {(1, 0): 300, (1, 1): 500, (2, 0): 600, (2, 1): 400}
    assert assign.assign(4, own, np.array([1.0, 1.0]), distances, edges).tolist() == [0, 0, 1, 1]
    tied = distances | {(1, 1): 300}
    assert assign.assign(4, own, np.array([1.0, 2.0]), tied, edges).tolist() == [0, 1, 1, 1]
    assert assign.assign(4, own, np.array([1.0, 2.0]), distances, edges).tolist() == [0, 0, 1, 1]
    # in a row 0-1-2-3-4, tract 4 is nearer station 0 but only touches station 1's tract, so it goes to station 1
    edges = [(0, 1), (1, 2), (2, 3), (3, 4)]
    distances = {(1, 0): 300, (2, 1): 300, (4, 0): 100, (4, 1): 800}
    assert assign.assign(5, own, np.array([1.0, 1.0]), distances, edges).tolist() == [0, 0, 1, 1, 1]
