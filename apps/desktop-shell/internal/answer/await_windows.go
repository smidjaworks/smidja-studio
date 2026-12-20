package answer

// Await is the button pressed, read once Show has returned: on Windows the dialog has closed by
// then and its button has answered, or none did (the dialog was dismissed), which is no.
func Await(answer <-chan bool) bool {
	select {
	case yes := <-answer:
		return yes
	default:
		return false
	}
}
