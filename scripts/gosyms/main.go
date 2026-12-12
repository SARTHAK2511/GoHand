// Command gosyms prints, as JSON, every top-level Go symbol under internal/ and cmd/ (non-test files) and the set of
// symbols reachable from cmd/gohand's main, plus those referenced directly from internal/loop (non-test code). It is the Go side of scripts/verify_goal.py (checks P1 and P2).
//
// Symbol ids are "<dir>.<Name>" or "<dir>.<Type>.<Method>" where <dir> is the package directory relative to the
// module root (for example "internal/loop.Agent.Run"). Reachability is a static approximation: an identifier that
// names a package-level declaration, a "pkg.Name" selector, or any selector whose name matches a method (by name,
// across all packages, so calls through interfaces count) is an edge. It over-approximates, it never misses a call.
package main

import (
	"encoding/json"
	"flag"
	"go/ast"
	"go/parser"
	"go/token"
	"os"
	"path/filepath"
	"sort"
	"strconv"
	"strings"
)

type node struct {
	id   string
	dir  string
	body []ast.Node
	file *fileInfo
}

type fileInfo struct {
	imports map[string]string // local name -> module-relative dir
}

func main() {
	root := flag.String("root", ".", "module root")
	entry := flag.String("entry", "cmd/gohand", "entry package dir (its main is the reachability root)")
	flag.Parse()
	mod := modulePath(*root)
	nodes := map[string]*node{}
	methodsByName := map[string][]string{}
	var inits []string
	fset := token.NewFileSet()
	for _, top := range []string{"internal", "cmd"} {
		_ = filepath.Walk(filepath.Join(*root, top), func(p string, info os.FileInfo, err error) error {
			if err != nil || info.IsDir() || !strings.HasSuffix(p, ".go") || strings.HasSuffix(p, "_test.go") {
				return nil
			}
			f, perr := parser.ParseFile(fset, p, nil, 0)
			if perr != nil {
				return nil
			}
			rel, _ := filepath.Rel(*root, filepath.Dir(p))
			dir := filepath.ToSlash(rel)
			fi := &fileInfo{imports: map[string]string{}}
			for _, im := range f.Imports {
				ip, _ := strconv.Unquote(im.Path.Value)
				if !strings.HasPrefix(ip, mod+"/") {
					continue
				}
				name := filepath.Base(ip)
				if im.Name != nil {
					name = im.Name.Name
				}
				fi.imports[name] = strings.TrimPrefix(ip, mod+"/")
			}
			for _, d := range f.Decls {
				switch d := d.(type) {
				case *ast.FuncDecl:
					id := dir + "." + d.Name.Name
					if d.Recv != nil && len(d.Recv.List) > 0 {
						id = dir + "." + recvName(d.Recv.List[0].Type) + "." + d.Name.Name
						methodsByName[d.Name.Name] = append(methodsByName[d.Name.Name], id)
					} else if d.Name.Name == "init" {
						id = dir + ".init@" + p
						inits = append(inits, id)
					}
					n := &node{id: id, dir: dir, file: fi}
					if d.Body != nil {
						n.body = append(n.body, d.Body)
					}
					if d.Type != nil {
						n.body = append(n.body, d.Type)
					}
					nodes[id] = n
				case *ast.GenDecl:
					for _, s := range d.Specs {
						switch s := s.(type) {
						case *ast.TypeSpec:
							nodes[dir+"."+s.Name.Name] = &node{id: dir + "." + s.Name.Name, dir: dir, file: fi, body: []ast.Node{s.Type}}
						case *ast.ValueSpec:
							for _, nm := range s.Names {
								if nm.Name == "_" {
									continue
								}
								n := &node{id: dir + "." + nm.Name, dir: dir, file: fi}
								for _, v := range s.Values {
									n.body = append(n.body, v)
								}
								if s.Type != nil {
									n.body = append(n.body, s.Type)
								}
								nodes[n.id] = n
							}
						}
					}
				}
			}
			return nil
		})
	}
	reach := map[string]bool{}
	loopRefs := map[string]bool{}
	queue := []string{*entry + ".main"}
	queue = append(queue, inits...)
	for len(queue) > 0 {
		id := queue[0]
		queue = queue[1:]
		if reach[id] {
			continue
		}
		n := nodes[id]
		if n == nil {
			continue
		}
		reach[id] = true
		visit := func(target string) {
			if _, ok := nodes[target]; ok && n.dir == "internal/loop" {
				loopRefs[target] = true
			}
			if _, ok := nodes[target]; ok && !reach[target] {
				queue = append(queue, target)
			}
		}
		for _, b := range n.body {
			ast.Inspect(b, func(x ast.Node) bool {
				switch x := x.(type) {
				case *ast.SelectorExpr:
					if pk, ok := x.X.(*ast.Ident); ok {
						if d, ok := n.file.imports[pk.Name]; ok {
							visit(d + "." + x.Sel.Name)
						}
					}
					for _, m := range methodsByName[x.Sel.Name] {
						visit(m)
					}
				case *ast.Ident:
					visit(n.dir + "." + x.Name)
				}
				return true
			})
		}
	}
	out := struct {
		Symbols   []string `json:"symbols"`
		Reachable []string `json:"reachable"`
		LoopRefs  []string `json:"loop_refs"`
	}{Symbols: []string{}, Reachable: []string{}, LoopRefs: []string{}}
	for id := range nodes {
		if strings.Contains(id, ".init@") {
			continue
		}
		out.Symbols = append(out.Symbols, id)
		if reach[id] {
			out.Reachable = append(out.Reachable, id)
		}
	}
	for id := range loopRefs {
		out.LoopRefs = append(out.LoopRefs, id)
	}
	sort.Strings(out.LoopRefs)
	sort.Strings(out.Symbols)
	sort.Strings(out.Reachable)
	_ = json.NewEncoder(os.Stdout).Encode(out)
}

func recvName(e ast.Expr) string {
	switch t := e.(type) {
	case *ast.StarExpr:
		return recvName(t.X)
	case *ast.IndexExpr:
		return recvName(t.X)
	case *ast.IndexListExpr:
		return recvName(t.X)
	case *ast.Ident:
		return t.Name
	}
	return "?"
}

func modulePath(root string) string {
	b, err := os.ReadFile(filepath.Join(root, "go.mod"))
	if err != nil {
		return ""
	}
	for _, l := range strings.Split(string(b), "\n") {
		if strings.HasPrefix(l, "module ") {
			return strings.TrimSpace(strings.TrimPrefix(l, "module "))
		}
	}
	return ""
}
