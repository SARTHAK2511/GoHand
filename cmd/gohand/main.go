// Command gohand is the Go port of Freehand's runtime (python3 src/agent.py): configured only by
// $FREEHAND_SESSION, the session directory (see internal/loop and docs/design.md). `gohand copilot ...` signs in to
// the optional Copilot support (see internal/providers/copilot).
package main

import (
	"os"

	"github.com/SARTHAK2511/GoHand/internal/loop"
	"github.com/SARTHAK2511/GoHand/internal/providers/copilot"
)

func main() {
	if len(os.Args) > 1 && os.Args[1] == "copilot" {
		os.Exit(copilot.Command(os.Args[2:], os.Stdin, os.Stdout, os.Stderr))
	}
	// `gohand drive <plan.json>` runs the interactive Agent entry points from a plan (see internal/loop/drive.go);
	// without arguments it is the headless runtime, `python3 src/agent.py`.
	if len(os.Args) == 3 && os.Args[1] == "drive" {
		os.Exit(loop.Drive(os.Args[2]))
	}
	os.Exit(loop.Main())
}
