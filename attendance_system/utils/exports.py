"""CSV export helper (standard library only)."""
import csv
import io

from flask import Response


def csv_response(filename, headers, rows):
    """Return a downloadable CSV. `rows` is an iterable of sequences."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(headers)
    writer.writerows(rows)
    # utf-8-sig so Excel opens Arabic/accented names correctly
    return Response(
        "\ufeff" + buffer.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
