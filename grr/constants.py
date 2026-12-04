"""Constants for the average-and-range method.

Values follow the AIAG MSA Reference Manual, 4th Edition (2010).
K1 is indexed by trials, K2 by operators, K3 by parts, D4 by trials.
"""

K1 = {2: 0.8862, 3: 0.5908}
K2 = {2: 0.7071, 3: 0.5231}
K3 = {2: 0.7071, 3: 0.5231, 4: 0.4467, 5: 0.4030, 6: 0.3742,
      7: 0.3534, 8: 0.3375, 9: 0.3249, 10: 0.3146}
D4 = {2: 3.267, 3: 2.574}

NDC_FACTOR = 1.41
MAX_AVR_PARTS = 10


def table_text():
    """Return the constant table as text."""
    lines = ["constant  index  value", "--------  -----  ------"]
    for name, table, what in (("K1", K1, "trials"), ("K2", K2, "operators"),
                              ("K3", K3, "parts"), ("D4", D4, "trials")):
        for index, value in table.items():
            lines.append(f"{name:<8}  {index:<5}  {value}")
        lines.append(f"({name} is indexed by {what})")
    return "\n".join(lines)
