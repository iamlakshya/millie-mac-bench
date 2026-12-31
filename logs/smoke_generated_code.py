def merge_intervals(intervals):
    """Merge overlapping or touching intervals. Returns a new sorted list of [start, end] pairs."""
    if not intervals:
        return []

    sorted_intervals = sorted(intervals, key=lambda x: (x[0], x[1]))

    merged = [list(sorted_intervals[0])]

    for start, end in sorted_intervals[1:]:
        if start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])

    return merged

src = [[5,7],[1,2],[2,3],[6,9],[20,21]]
copy = [list(x) for x in src]
assert [list(x) for x in merge_intervals(src)] == [[1,3],[5,9],[20,21]]
assert src == copy
assert merge_intervals([]) == []
assert [list(x) for x in merge_intervals([[1,10],[2,3]])] == [[1,10]]
print("PASS")
