"""A keyword router: the kind of first version an eval should catch out. Reads one case as JSON on stdin."""
import json
import sys

text = json.load(sys.stdin)["input"].lower()
RULES = [("billing", ("charg", "invoice", "refund", "bill", "subscription", "payment", "renewal")),
         ("account", ("password", "log in", "two-factor", "account", "email address")),
         ("bug", ("crash", "error", "nothing", "broken", "blank", "greys out", "expired", "no results", "data")),
         ("how-to", ("how do i", "how can i", "shortcut", "best way", "where"))]
print(next((label for label, keys in RULES if any(k in text for k in keys)), "how-to"))
