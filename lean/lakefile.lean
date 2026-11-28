import Lake
open Lake DSL

package "Howzat" where
  version := v!"0.1.0"

lean_lib «Howzat» where
  leanOptions := #[⟨`autoImplicit, false⟩]

@[default_target]
lean_exe "howzat" where
  root := `Main
