from dataclasses import dataclass

from .form import INSERT
from .view import View
from .wire import base_ref


@dataclass(frozen=True)
class Segment:
    id: tuple
    duration: int
    clock: int
    parent: tuple | None


def id_sort_key(segment_id):
    """Deterministic tie-break for nodes with equal RGA ordering clocks."""
    if segment_id[0] == 'B':
        return (0, segment_id[1])
    return (1, segment_id[1], segment_id[2])


def compress_selection(segment_ids):
    """Compress an exact contiguous playback span into slot-friendly tokens."""
    tokens = []
    index = 0
    while index < len(segment_ids):
        segment_id = segment_ids[index]
        if segment_id[0] != 'B':
            tokens.append(('ref', segment_id))
            index += 1
            continue

        start = segment_id[1]
        end = index + 1
        next_base = start + 1
        while (
            end < len(segment_ids)
            and segment_ids[end][0] == 'B'
            and segment_ids[end][1] == next_base
        ):
            next_base += 1
            end += 1
        tokens.append(('range', start, end - index))
        index = end
    return tuple(tokens)


class Projection:
    """Identity-aware, order-convergent exposure sheet.

    Reel segments form the initial RGA chain.  Every insert carries the
    identity of the segment immediately before its signed gap and a Lamport
    ordering clock; removals carry the exact selected segment identities.
    Tombstones remain in the ordering tree so that inserts in a removed span
    keep their originally specified place relative to surviving segments.
    """

    def __init__(self, original):
        self.original = tuple(original)
        self.nodes = {}
        self.children = {}
        self.dead = set()
        self.pending = []
        self.applied_keys = set()

        for index, duration in enumerate(self.original):
            segment_id = base_ref(index)
            parent = base_ref(index - 1) if index else None
            self._install(Segment(segment_id, duration, index, parent))

    def _install(self, segment):
        if segment.id in self.nodes:
            return
        self.nodes[segment.id] = segment
        self.children.setdefault(segment.parent, []).append(segment.id)

    def _sorted_children(self, parent):
        return sorted(
            self.children.get(parent, ()),
            key=lambda segment_id: (
                self.nodes[segment_id].clock,
                id_sort_key(segment_id),
            ),
            reverse=True,
        )

    def _live_order(self):
        order = []
        # Iterative pre-order traversal: a 16384-segment reel must not hit
        # Python's recursion limit.
        stack = list(reversed(self._sorted_children(None)))
        while stack:
            segment_id = stack.pop()
            if segment_id not in self.dead:
                order.append(segment_id)
            children = self._sorted_children(segment_id)
            stack.extend(reversed(children))
        return order

    def current_segments(self):
        return [self.nodes[segment_id] for segment_id in self._live_order()]

    @property
    def row_count(self):
        return len(self._live_order())

    # Compatibility with callers that only need the current duration list.
    @property
    def rows(self):
        return [segment.duration for segment in self.current_segments()]

    def read(self):
        return View.capture(
            self.nodes[segment_id].duration for segment_id in self._live_order()
        )

    def next_clock(self):
        if not self.nodes:
            return 0
        return max(segment.clock for segment in self.nodes.values()) + 1

    def insertion_plan(self, position):
        segments = self.current_segments()
        parent = segments[position - 1].id if position > 0 else None
        return parent, self.next_clock()

    def removal_plan(self, start, count):
        segments = self.current_segments()
        selected = [segment.id for segment in segments[start:start + count]]
        return compress_selection(selected)

    def _selection_ids(self, edit):
        selected = []
        for token in edit.selection:
            if token[0] == 'range':
                _, start, count = token
                selected.extend(base_ref(index) for index in range(start, start + count))
            else:
                selected.append(token[1])
        return selected

    def _is_ready(self, edit):
        if edit.kind == INSERT:
            if edit.node_id in self.nodes:
                return True
            if edit.clock is None and not edit.selection:
                return True
            return edit.parent is None or edit.parent in self.nodes

        if edit.selection:
            try:
                return all(
                    segment_id in self.nodes
                    for segment_id in self._selection_ids(edit)
                )
            except (TypeError, ValueError):
                return False
        return True

    def _apply(self, edit):
        if edit.kind == INSERT:
            segment_id = edit.node_id
            if segment_id in self.nodes:
                return

            if edit.clock is None and not edit.selection:
                # Legacy positional packet: interpret its index against the
                # current canonical order.
                ordered = self._live_order()
                parent = ordered[edit.position - 1] if edit.position > 0 else None
                clock = self.next_clock()
            else:
                if edit.parent is not None and edit.parent not in self.nodes:
                    raise ValueError('insert predecessor is not present')
                parent = edit.parent
                clock = edit.clock
                if clock is None:
                    clock = self.next_clock()

            self._install(Segment(segment_id, edit.amount, clock, parent))
            return

        if edit.selection:
            selected = self._selection_ids(edit)
            for segment_id in selected:
                if segment_id not in self.nodes:
                    raise ValueError('removal selection is not present')
                self.dead.add(segment_id)
            return

        # Legacy positional removal.
        ordered = self._live_order()
        del ordered[edit.position:edit.position + edit.amount]
        self.dead.update(ordered)

    def _drain_pending(self):
        while self.pending:
            remaining = []
            progressed = False
            for edit in self.pending:
                if self._is_ready(edit):
                    self._apply(edit)
                    progressed = True
                else:
                    remaining.append(edit)
            self.pending = remaining
            if not progressed:
                break

    def include(self, edit):
        if edit.key in self.applied_keys:
            return
        self.applied_keys.add(edit.key)

        if not self._is_ready(edit):
            self.pending.append(edit)
            return

        self._apply(edit)
        self._drain_pending()
