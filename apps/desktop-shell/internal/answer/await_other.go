//go:build !windows

package answer

// Await waits for the button pressed: GTK's dialog runs on after Show has returned, and its
// button answers from another goroutine. A dialog closed with Escape answers with its cancel
// button.
func Await(answer <-chan bool) bool {
	return <-answer
}
