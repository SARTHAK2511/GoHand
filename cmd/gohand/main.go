// Command gohand is the Go port of Freehand's runtime (python3 src/agent.py): configured only by
// $FREEHAND_SESSION, the session directory (see internal/loop and docs/design.md).
package main

import (
	"os"

	"github.com/SARTHAK2511/GoHand/internal/loop"
)

func main() { os.Exit(loop.Main()) }
