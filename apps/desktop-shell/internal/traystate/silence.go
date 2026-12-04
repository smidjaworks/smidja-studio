package traystate

// SilentReads is how many asks in a row the server may leave unanswered (`GET /health`, every
// few seconds, each waiting a few) before the tray says it does not answer: a minute or so, past
// a long save or a busy moment.
const SilentReads = 10

// NotAnswering is the tray while a server that answered stops answering, though it still runs
// (hung); Restart offers to start it again, only where the window started it.
func NotAnswering(canRestart bool) State {
	return State{Tone: Failed, Words: "the server does not answer", Restart: canRestart}
}

// Silence counts the asks in a row the server did not answer.
type Silence struct{ reads int }

// Heard notes one ask, and answers whether the server has now been silent too long.
func (s *Silence) Heard(answered bool) bool {
	if answered {
		s.reads = 0
		return false
	}
	s.reads++
	return s.reads >= SilentReads
}
