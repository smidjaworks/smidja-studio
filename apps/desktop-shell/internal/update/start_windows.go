package update

// Start starts the setup updates\pending.txt names, and leaves it running.
func Start(home string) error {
	setup, err := Pending(home)
	if err != nil {
		return err
	}
	return Command(setup).Start()
}
