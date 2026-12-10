import subprocess, tempfile, pathlib, time

def certify(a : int, b: int, claimed : int):
    src = f"example : {a} + {b} = {claimed} := by decide\n"
    path = pathlib.Path(tempfile.mkdtemp()) / "Cert.lean"
    path.write_text(src, encoding = "utf-8")
    t = time.perf_counter()
    r = subprocess.run(["lean" , str(path)], capture_output = True, text = True, timeout = 10)
    return r.returncode == 0, round(time.perf_counter() - t, 2), r.stdout.strip()

print(certify(2, 3, 5))  # true claim
print(certify(2, 3, 6))  # false claim

def certify_pair (a : int, b : int, claimed : int):
    src = f"example : ({{ fst := {a}, snd := {b}}} : Nat × Nat).snd = {claimed} := by decide\n"
    path = pathlib.Path(tempfile.mkdtemp()) / "Cert.lean"
    path.write_text(src, encoding = "utf-8")
    t = time.perf_counter()
    r = subprocess.run(["lean" , str(path)], capture_output = True, text = True, timeout = 10)
    return r.returncode == 0, round(time.perf_counter() - t, 2), r.stdout.strip()

print(certify_pair(2, 3, 3))  # true claim
print(certify_pair(2, 3, 4))  # false claim