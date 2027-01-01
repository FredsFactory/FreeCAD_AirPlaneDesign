"""The process that runs FlexFoil: a JSON request on stdin, a JSON line of progress after each packet of angles,
then the JSON answer as the last line of stdout.

Run as a script by ``analyzer.FlexFoilAnalyzer``. It imports nothing of the workbench: the Python shipped with FreeCAD
has a ``freecad`` package of its own, which only imports inside FreeCAD.
"""

import json
import math
import sys


def _number(value):
    return float(value) if math.isfinite(value) else None


def _emit(line):
    sys.stdout.write("\n" + json.dumps(line, allow_nan=False) + "\n")
    sys.stdout.flush()


def solve(request):
    import flexfoil

    coords = request["coords"]
    foil = flexfoil.from_coordinates([p[0] for p in coords], [p[1] for p in coords])
    alphas = request["alphas"]
    chunk = max(1, int(request.get("chunk") or len(alphas) or 1))
    points, failed = [], []
    for start in range(0, len(alphas), chunk):
        # store=False: the solver must not keep a database in the home folder of the user
        polar = foil.polar(alpha=alphas[start:start + chunk], Re=request["reynolds"], mach=request["mach"], ncrit=request["ncrit"], store=False)
        new, lost = [], []
        for result in polar.results:
            values = {"alpha": result.alpha, "cl": _number(result.cl), "cd": _number(result.cd), "cm": _number(result.cm),
                      "x_tr_upper": _number(result.x_tr_upper), "x_tr_lower": _number(result.x_tr_lower)}
            # a point that did not converge holds meaningless numbers: only its angle is reported
            if result.converged and None not in (values["cl"], values["cd"], values["cm"]):
                new.append(values)
            else:
                lost.append(result.alpha)
        points += new
        failed += lost
        _emit({"progress": min(start + chunk, len(alphas)), "total": len(alphas), "points": new, "failed": lost})
    try:
        from importlib.metadata import version

        engine = "flexfoil " + version("flexfoil")
    except Exception:  # noqa: BLE001 - the version is only a piece of information
        engine = "flexfoil"
    return {"ok": True, "engine": engine, "points": points, "failed": failed}


def main():
    try:
        answer = solve(json.load(sys.stdin))
    except BaseException as exc:  # noqa: BLE001 - a panic of the native module is not an Exception
        answer = {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
    _emit(answer)


if __name__ == "__main__":
    main()
