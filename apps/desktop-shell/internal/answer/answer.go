// Package answer waits for the button a person pressed in one of the system's message dialogs
// (Wails' MessageDialog: "Quit?"). Its buttons answer on a channel (Ask), and Await reads it as
// the system shows the dialog: on Windows Show returns once the dialog has closed, its button
// already said; elsewhere (GTK) Show returns at once and the button answers later, from another
// goroutine.
package answer

// Ask is the channel a dialog's buttons answer on: room for one answer, so a button never waits.
func Ask() chan bool { return make(chan bool, 1) }

// Say is a button's answer; a second one (there never is) is dropped.
func Say(answer chan<- bool, yes bool) {
	select {
	case answer <- yes:
	default:
	}
}
