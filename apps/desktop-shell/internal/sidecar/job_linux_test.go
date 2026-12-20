package sidecar

import (
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"strings"
	"syscall"
	"testing"
	"time"
)

// started is sh with a child of its own, both in the server's group, and a channel closed once
// sh has ended (as the shell's watchServer does).
func started(t *testing.T, script string) (*exec.Cmd, chan struct{}) {
	t.Helper()
	command := exec.Command("sh", "-c", script)
	if err := StartInJob(command); err != nil {
		t.Fatal(err)
	}
	exited := make(chan struct{})
	go func() {
		_ = command.Wait()
		close(exited)
	}()
	return command, exited
}

// groupGone says whether nothing is left running in the process group led by pid, within a
// second. A zombie counts as gone: in a container with no init nobody may reap it.
func groupGone(pid int) bool {
	for range 50 {
		if livingIn(pid) == 0 {
			return true
		}
		time.Sleep(20 * time.Millisecond)
	}
	return false
}

// livingIn counts the processes of group that are not zombies, from /proc/<pid>/stat.
func livingIn(group int) int {
	stats, _ := filepath.Glob("/proc/[0-9]*/stat")
	living := 0
	for _, path := range stats {
		stat, err := os.ReadFile(path)
		if err != nil {
			continue
		}
		// pid (comm) state ppid pgrp ...: comm may hold spaces, so read after its last ')'.
		fields := strings.Fields(string(stat[strings.LastIndexByte(string(stat), ')')+1:]))
		if len(fields) < 3 || fields[0] == "Z" {
			continue
		}
		if pgrp, _ := strconv.Atoi(fields[2]); pgrp == group {
			living++
		}
	}
	return living
}

func TestTheServerLeadsAGroupOfItsOwn(t *testing.T) {
	command, exited := started(t, "sleep 30")
	defer EndAll(command)
	group, err := syscall.Getpgid(command.Process.Pid)
	if err != nil || group != command.Process.Pid {
		t.Fatalf("group %d, %v; want %d", group, err, command.Process.Pid)
	}
	Stop(command, exited)
}

func TestStopEndsTheServerAndWhatItStarted(t *testing.T) {
	command, exited := started(t, "sleep 30 & sleep 30")
	Stop(command, exited)
	select {
	case <-exited:
	case <-time.After(2 * time.Second):
		t.Fatal("the server still runs")
	}
	if !groupGone(command.Process.Pid) {
		t.Fatal("what the server started still runs")
	}
}

func TestStopKillsAServerThatWillNotEnd(t *testing.T) {
	command, exited := started(t, "trap '' TERM; sleep 30 & wait")
	ignoresTerm(t, command.Process.Pid) // else TERM could land before the trap is set
	begun := time.Now()
	Stop(command, exited)
	if !groupGone(command.Process.Pid) {
		t.Fatal("the group outlived SIGKILL")
	}
	if waited := time.Since(begun); waited < stopGrace-time.Second {
		t.Errorf("killed after %v, before the grace was out", waited)
	}
}

func TestEndAllKillsWhatTheServerLeft(t *testing.T) {
	command, exited := started(t, "sleep 30 & exit 0")
	<-exited // the server ended; its child runs on in the group
	EndAll(command)
	if !groupGone(command.Process.Pid) {
		t.Fatal("what the server left still runs")
	}
}

func TestAProgramInASessionOfItsOwnOutlivesTheGroup(t *testing.T) {
	// The editors the server opens start a session of their own (platforms/posix.py), so quitting
	// never kills one holding unsaved work.
	editor := exec.Command("sleep", "30")
	editor.SysProcAttr = &syscall.SysProcAttr{Setsid: true}
	if err := editor.Start(); err != nil {
		t.Fatal(err)
	}
	defer func() { _ = editor.Process.Kill(); _ = editor.Wait() }()
	command, exited := started(t, "sleep 30")
	Stop(command, exited)
	if err := syscall.Kill(editor.Process.Pid, 0); err != nil {
		t.Fatalf("the editor ended with the server: %v", err)
	}
}

// ignoresTerm waits until the process says, in /proc, that it ignores SIGTERM.
func ignoresTerm(t *testing.T, pid int) {
	t.Helper()
	const term = uint64(1) << (15 - 1)
	for deadline := time.Now().Add(2 * time.Second); time.Now().Before(deadline); time.Sleep(10 * time.Millisecond) {
		status, err := os.ReadFile(fmt.Sprintf("/proc/%d/status", pid))
		if err != nil {
			continue
		}
		for _, line := range strings.Split(string(status), "\n") {
			if hex, ok := strings.CutPrefix(line, "SigIgn:"); ok {
				if mask, err := strconv.ParseUint(strings.TrimSpace(hex), 16, 64); err == nil && mask&term != 0 {
					return
				}
			}
		}
	}
	t.Fatal("the server never set its TERM trap")
}
