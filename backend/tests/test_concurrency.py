"""Phase 6: several users working at the same moment (real threads, real PostgreSQL transactions)."""
import threading

from fastapi.testclient import TestClient

from app.main import app


def _parallel(n, fn):
    barrier = threading.Barrier(n)
    results = [None] * n

    def run(i):
        barrier.wait()
        results[i] = fn(i)

    threads = [threading.Thread(target=run, args=(i,)) for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(60)
    return results


def _clone(c):
    """A second connection with the same session cookie (TestClient is not shared between threads)."""
    other = TestClient(app)
    other.cookies.update(c.cookies)
    other.headers["X-CSRF-Token"] = c.csrf
    return other


def test_parallel_creation_gives_unique_reference_numbers(admin):
    clients = [_clone(admin) for _ in range(8)]
    res = _parallel(8, lambda i: clients[i].post("/api/scenarios", json={"origin": "inventory", "name_ar": f"سيناريو متزامن {i}"}))
    assert [r.status_code for r in res] == [201] * 8, [r.text for r in res if r.status_code != 201]
    refs = [r.json()["reference_no"] for r in res]
    assert len(set(refs)) == 8
    nums = sorted(int(x.rsplit("-", 1)[1]) for x in refs)
    assert nums == list(range(nums[0], nums[0] + 8))  # no gaps, no duplicates
    for c in clients:
        c.close()


def test_simultaneous_edits_of_the_same_section_one_wins_the_other_gets_a_conflict(admin):
    sid = admin.post("/api/scenarios", json={"origin": "inventory", "name_ar": "سيناريو تعديل متزامن"}).json()["id"]
    v = admin.get(f"/api/scenarios/{sid}").json()["basic"]["version"]
    clients = [_clone(admin) for _ in range(4)]
    res = _parallel(4, lambda i: clients[i].put(f"/api/scenarios/{sid}/basic",
                                                json={"name_ar": f"اسم من المستخدم {i}", "version": v}))
    codes = sorted(r.status_code for r in res)
    assert codes == [200, 409, 409, 409], [r.text for r in res]
    winner = next(r for r in res if r.status_code == 200).json()["basic"]["name_ar"]
    assert admin.get(f"/api/scenarios/{sid}").json()["basic"]["name_ar"] == winner
    for c in clients:
        c.close()


def test_parallel_assignment_numbers_are_unique(admin, make_user):
    emp = make_user("prog_conc", ["programmer"], login=False)
    sids = [admin.post("/api/scenarios", json={"origin": "inventory", "name_ar": f"سيناريو تكليف {i}"}).json()["id"] for i in range(6)]
    clients = [_clone(admin) for _ in range(6)]
    res = _parallel(6, lambda i: clients[i].post("/api/assignments", json={
        "scenario_id": sids[i], "assignee_id": emp["id"], "sections": ["technical"], "due_date": "2030-01-31"}))
    assert all(r.status_code == 201 for r in res), [r.text for r in res]
    nos = [r.json()["assignment_no"] for r in res]
    assert len(set(nos)) == 6
    for c in clients:
        c.close()
