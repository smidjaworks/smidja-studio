package board

import (
	"fmt"
	"sort"
	"strings"

	"github.com/ppincak/smidja-studio/apps/workbench-mcp/internal/contract"
)

// A note longer than this is shown cut, with how much is left out.
const shownText = 2000

// Text is a board as lines a model reads: a head, each group with what it holds, the things in no
// group, then the relations; every thing with its id, in reading order (top to bottom, then left
// to right), as the board's markdown export orders them.
func Text(id, name string, isOpen bool, board contract.Board) string {
	var out strings.Builder
	edges := len(board.Edges)
	head := fmt.Sprintf("board %s · %s · %d things, %d relations", id, quoted(name), countThings(board), edges)
	if isOpen {
		head += " · open in the workbench"
	}
	out.WriteString(head + "\n")
	if len(board.Items) == 0 {
		out.WriteString("\n(empty)\n")
		return out.String()
	}
	items := reading(board.Items)
	titles := map[string]string{}
	for _, item := range items {
		titles[item.Id] = title(item)
	}
	for _, group := range items {
		if group.Kind != contract.BoardItemKindGroup {
			continue
		}
		out.WriteString("\n" + line(group) + "\n")
		for _, item := range items {
			if item.Group != nil && *item.Group == group.Id {
				out.WriteString(indent(line(item), "  ") + "\n")
			}
		}
	}
	loose := false
	for _, item := range items {
		if item.Kind == contract.BoardItemKindGroup || item.Group != nil {
			continue
		}
		if !loose {
			out.WriteString("\n")
			loose = true
		}
		out.WriteString(line(item) + "\n")
	}
	if edges > 0 {
		out.WriteString("\nrelations\n")
		for _, edge := range board.Edges {
			out.WriteString("  " + relation(edge, titles) + "\n")
		}
	}
	return out.String()
}

func countThings(board contract.Board) int { return len(board.Items) }

func reading(items []contract.BoardItem) []contract.BoardItem {
	sorted := append([]contract.BoardItem(nil), items...)
	sort.SliceStable(sorted, func(i, j int) bool {
		if sorted[i].Y != sorted[j].Y {
			return sorted[i].Y < sorted[j].Y
		}
		return sorted[i].X < sorted[j].X
	})
	return sorted
}

func quoted(name string) string {
	if name == "" {
		return "(no name)"
	}
	return fmt.Sprintf("%q", name)
}

// title is what the board shows as a thing's name: a note's first line without its #s.
func title(item contract.BoardItem) string {
	switch item.Kind {
	case contract.BoardItemKindNote:
		if item.Text == nil {
			return ""
		}
		first, _, _ := strings.Cut(strings.TrimSpace(*item.Text), "\n")
		return strings.TrimSpace(strings.TrimLeft(first, "#"))
	case contract.BoardItemKindGroup, contract.BoardItemKindPicture:
		if item.Name != nil {
			return *item.Name
		}
	case contract.BoardItemKindSwatch:
		return "swatch"
	case contract.BoardItemKindInk:
		return "drawing"
	}
	return ""
}

// line is one thing: its kind, id and what it holds.
func line(item contract.BoardItem) string {
	switch item.Kind {
	case contract.BoardItemKindGroup:
		return fmt.Sprintf("group %s %s", item.Id, quoted(title(item)))
	case contract.BoardItemKindNote:
		kind := "note"
		if item.Page != nil && *item.Page {
			kind = "page"
		}
		text := ""
		if item.Text != nil {
			text = *item.Text
		}
		if runes := []rune(text); len(runes) > shownText {
			text = string(runes[:shownText]) + fmt.Sprintf("\n… (%d more characters)", len(runes)-shownText)
		}
		return fmt.Sprintf("%s %s:\n%s", kind, item.Id, indent(text, "    "))
	case contract.BoardItemKindSwatch:
		colours := make([]string, len(item.Colours))
		for i, hex := range item.Colours {
			colours[i] = hex
			if i < len(item.Names) && item.Names[i] != "" {
				colours[i] += " " + item.Names[i]
			}
		}
		return fmt.Sprintf("swatch %s: %s", item.Id, strings.Join(colours, ", "))
	case contract.BoardItemKindPicture:
		return fmt.Sprintf("picture %s: %s", item.Id, quoted(title(item)))
	case contract.BoardItemKindInk:
		return fmt.Sprintf("drawing %s", item.Id)
	}
	return fmt.Sprintf("%s %s", item.Kind, item.Id)
}

func relation(edge contract.BoardEdge, titles map[string]string) string {
	end := func(id string) string {
		if t := titles[id]; t != "" {
			return fmt.Sprintf("%s (%s)", id, t)
		}
		return id
	}
	label := edge.Label
	if label == "" {
		label = "—"
	}
	text := fmt.Sprintf("%s: %s —%s→ %s", edge.Id, end(edge.From), label, end(edge.To))
	if edge.Loose != nil && *edge.Loose {
		text += " (loose)"
	}
	if edge.Note != nil && *edge.Note != "" {
		text += "\n" + indent(*edge.Note, "    ")
	}
	return text
}

func indent(text, by string) string {
	lines := strings.Split(text, "\n")
	for i, l := range lines {
		lines[i] = by + l
	}
	return strings.Join(lines, "\n")
}
