// Package golden loads the golden vectors written by parity/gen_golden.py for use in Go tests.
//
//	for _, c := range golden.Load(t, "jsonx") { ... c.Fn, c.Args, c.Want ... }
//
// Args and Want are jsonx values (ints stay int64/*big.Int, floats float64, objects *jsonx.Object).
package golden

import (
	"os"
	"path/filepath"
	"testing"

	"github.com/SARTHAK2511/GoHand/internal/jsonx"
)

// Case is one vector.
type Case struct {
	Fn   string
	Name string
	Args []any
	Want any
}

// Root returns the repository root (the directory holding go.mod).
func Root(t testing.TB) string {
	t.Helper()
	dir, err := os.Getwd()
	if err != nil {
		t.Fatal(err)
	}
	for {
		if _, err := os.Stat(filepath.Join(dir, "go.mod")); err == nil {
			return dir
		}
		parent := filepath.Dir(dir)
		if parent == dir {
			t.Fatal("golden: go.mod not found above the test directory")
		}
		dir = parent
	}
}

// Load reads parity/golden/<pkg>.json. A missing file fails the test (run `make golden`).
func Load(t testing.TB, pkg string) []Case {
	t.Helper()
	raw, err := os.ReadFile(filepath.Join(Root(t), "parity", "golden", pkg+".json"))
	if err != nil {
		t.Fatalf("golden vectors for %q missing: %v (run `make golden`)", pkg, err)
	}
	v, err := jsonx.UnmarshalBytes(raw)
	if err != nil {
		t.Fatalf("golden %s: %v", pkg, err)
	}
	doc := v.(*jsonx.Object)
	list, _ := doc.Get("cases")
	var out []Case
	for _, it := range list.([]any) {
		o := it.(*jsonx.Object)
		c := Case{}
		if x, ok := o.Get("fn"); ok {
			c.Fn = x.(string)
		}
		if x, ok := o.Get("name"); ok {
			c.Name = x.(string)
		}
		if x, ok := o.Get("args"); ok {
			c.Args = x.([]any)
		}
		c.Want, _ = o.Get("want")
		out = append(out, c)
	}
	return out
}

// Obj asserts v is an object.
func Obj(v any) *jsonx.Object { return v.(*jsonx.Object) }
