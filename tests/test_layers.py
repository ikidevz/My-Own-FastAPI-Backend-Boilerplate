import re
from pathlib import Path


def test_only_the_data_layer_builds_queries():
    allowed = {"repository.py", "models.py", "session.py"}
    query = re.compile(r"from sqlalchemy(\.exc)? import|db\.(execute|scalar|scalars|get|add)\(")
    assert [str(p) for p in Path("app").rglob("*.py")
            if p.name not in allowed and p.parent.name != "db" and query.search(p.read_text())] == []

def test_only_services_own_transactions():
    lower = [p for p in Path("app").rglob("*.py") if p.name == "repository.py" or "router" in p.name]
    assert [str(p) for p in lower if ".commit(" in p.read_text()] == []

def test_core_does_not_depend_on_features():
    assert [str(p) for p in Path("app/core").rglob("*.py") if "app.features" in p.read_text()] == []
