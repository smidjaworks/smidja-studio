//go:build !windows

package sidecar

import (
	"os/exec"
	"runtime"
	"syscall"
	"time"
)

// StartInJob starts command in a process group of its own, so the server and whatever it starts
// (but the editors it opens, which start a session of their own) are ended together (Stop,
// EndAll). On Linux the server is also killed when this process goes, killed included
// (deathSignal): the kernel sends that when the thread that started it ends, so it is started from
// a goroutine that keeps its thread for as long as this process lives (one parked thread per
// start). What the server started is not reached that way when the window is killed: only when
// it quits (EndAll).
func StartInJob(command *exec.Cmd) error {
	attributes := &syscall.SysProcAttr{Setpgid: true}
	deathSignal(attributes)
	command.SysProcAttr = attributes
	started := make(chan error, 1)
	go func() {
		runtime.LockOSThread() // never unlocked: the thread lives as long as the process
		started <- command.Start()
		select {}
	}()
	return <-started
}

// stopGrace is how long the server's group has to end after SIGTERM before it is killed.
const stopGrace = 5 * time.Second

// Stop ends the server and what it started: its group is asked to end (SIGTERM), and killed
// (SIGKILL) once the server has exited or stopGrace has gone by.
func Stop(command *exec.Cmd, exited <-chan struct{}) {
	if command.Process == nil {
		return
	}
	group := -command.Process.Pid
	_ = syscall.Kill(group, syscall.SIGTERM)
	select {
	case <-exited:
	case <-time.After(stopGrace):
	}
	_ = syscall.Kill(group, syscall.SIGKILL)
}

// EndAll kills whatever is left of the server's group as the window quits, as Windows' job does
// when the window's process ends.
func EndAll(command *exec.Cmd) {
	if command.Process != nil {
		_ = syscall.Kill(-command.Process.Pid, syscall.SIGKILL)
	}
}
