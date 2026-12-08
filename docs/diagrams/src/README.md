# Diagram sources

The HTML diagrams in `docs/diagrams/` are generated from these scripts
(default diagram-design skin; coordinates on a 4px grid).

```bash
cd docs/diagrams/src
python3 gen_system.py ../gitops-system.html
python3 gen_flow.py   ../gitops-flow.html
```

`dgen.py` holds the shared palette, node/label/arrow helpers and the page shell.
If you have the diagram-design skill installed, check the output with its
`scripts/self_check.py` and `scripts/verify_geometry.py`.
