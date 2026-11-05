// Package place says where a new thing goes on a board, so a model never names coordinates,
// and which group each thing is in, the way the page reckons it.
//
// The page decides a thing's group by where it is (panels/board/model.ts groupAt): the smallest
// group whose frame holds the thing's centre. Every change goes through the page's regroup the
// next time the person edits the board, so a thing is put inside its group's frame rather than
// only named in its `group` field, and Regroup answers the fields that agree with the frames.
package place

import (
	"math"
	"sort"

	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/contract"
)

// Gap is the space left between things placed.
const Gap = 40

// A group's frame round what it holds (kinds.tsx createGroup): a margin each side, and room for
// its title above.
const (
	groupSide = 24
	groupTop  = 44
)

// Rect is a frame on the board, in board pixels.
type Rect struct{ X, Y, W, H float64 }

// Of is an item's frame.
func Of(item contract.BoardItem) Rect { return Rect{item.X, item.Y, item.W, item.H} }

func (r Rect) right() float64  { return r.X + r.W }
func (r Rect) bottom() float64 { return r.Y + r.H }

func (r Rect) overlaps(o Rect) bool {
	return r.X < o.right() && o.X < r.right() && r.Y < o.bottom() && o.Y < r.bottom()
}

func (r Rect) holds(x, y float64) bool {
	return x >= r.X && x <= r.right() && y >= r.Y && y <= r.bottom()
}

// Bounds is the frame round rects; the zero Rect for none.
func Bounds(rects []Rect) Rect {
	if len(rects) == 0 {
		return Rect{}
	}
	left, top := math.Inf(1), math.Inf(1)
	right, bottom := math.Inf(-1), math.Inf(-1)
	for _, r := range rects {
		left, top = math.Min(left, r.X), math.Min(top, r.Y)
		right, bottom = math.Max(right, r.right()), math.Max(bottom, r.bottom())
	}
	return Rect{left, top, right - left, bottom - top}
}

// Around is a group's frame round what it holds.
func Around(held Rect) Rect {
	return Rect{held.X - groupSide, held.Y - groupTop, held.W + 2*groupSide, held.H + groupTop + groupSide}
}

func frames(items []contract.BoardItem) []Rect {
	rects := make([]Rect, len(items))
	for i, item := range items {
		rects[i] = Of(item)
	}
	return rects
}

// Below is a w×h frame under everything on the board, at its left edge: free of every thing and
// in no group.
func Below(items []contract.BoardItem, w, h float64) Rect {
	if len(items) == 0 {
		return Rect{0, 0, w, h}
	}
	all := Bounds(frames(items))
	return Rect{all.X, all.bottom() + Gap, w, h}
}

// Beside is a w×h frame to the right of near, moved down until it overlaps nothing but the group
// near is in.
func Beside(items []contract.BoardItem, near contract.BoardItem, w, h float64) Rect {
	at := Rect{near.X + near.W + Gap, near.Y, w, h}
	for tries := 0; tries < 200 && blocked(items, at, near.Group); tries++ {
		at.Y += Gap
	}
	return at
}

// blocked is whether at overlaps any thing, a group other than within (the group the new thing
// joins) counting as a thing.
func blocked(items []contract.BoardItem, at Rect, within *string) bool {
	for _, item := range items {
		if within != nil && item.Id == *within {
			continue
		}
		if Of(item).overlaps(at) {
			return true
		}
	}
	return false
}

// Into is a w×h frame inside group, under what it holds already, and the group's frame grown to
// hold it.
func Into(items []contract.BoardItem, group contract.BoardItem, w, h float64) (Rect, Rect) {
	var held []Rect
	for _, item := range items {
		if item.Group != nil && *item.Group == group.Id {
			held = append(held, Of(item))
		}
	}
	at := Rect{group.X + groupSide, group.Y + groupTop, w, h}
	if len(held) > 0 {
		members := Bounds(held)
		at = Rect{members.X, members.bottom() + Gap, w, h}
	}
	frame := Of(group)
	grown := Bounds([]Rect{frame, {at.X - groupSide, at.Y, at.W + 2*groupSide, at.H + groupSide}})
	return at, grown
}

// Regroup answers, for every thing whose `group` field disagrees with the frames, the group it
// is in ("" for none): the smallest group holding its centre, as the page's groupAt reckons it.
func Regroup(items []contract.BoardItem) map[string]string {
	var groups []contract.BoardItem
	for _, item := range items {
		if item.Kind == contract.BoardItemKindGroup {
			groups = append(groups, item)
		}
	}
	sort.SliceStable(groups, func(i, j int) bool { return groups[i].W*groups[i].H < groups[j].W*groups[j].H })
	changed := map[string]string{}
	for _, item := range items {
		if item.Kind == contract.BoardItemKindGroup {
			continue
		}
		in := ""
		cx, cy := item.X+item.W/2, item.Y+item.H/2
		for _, group := range groups {
			if Of(group).holds(cx, cy) {
				in = group.Id
				break
			}
		}
		was := ""
		if item.Group != nil {
			was = *item.Group
		}
		if in != was {
			changed[item.Id] = in
		}
	}
	return changed
}
