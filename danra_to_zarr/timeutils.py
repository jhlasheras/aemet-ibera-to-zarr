from datetime import datetime, timedelta


DATE_FORMAT = "%Y-%m-%dT%H:%M"


def create_date_slice(time_arg: str | slice):
    """
    Replaces (I hope) dmidc.utils.normalise_time_argument
    """
    if isinstance(time_arg, str):
        date_ini = datetime.strptime(time_arg, DATE_FORMAT)
        return slice(date_ini, date_ini)

    if isinstance(time_arg, slice):
        if time_arg.start is None or time_arg.stop is None:
            raise ValueError("The slice must have a defined start and stop")
        
        date_ini = datetime.strptime(time_arg.start, DATE_FORMAT)
        date_end = datetime.strptime(time_arg.stop, DATE_FORMAT)
        return slice(date_ini, date_end)
    
    raise TypeError("The argument must be str or slice of str")


def split_date_slice_3h(time_arg: slice):
    """
    The reconstruction of IBERA will be done using three-hour intervals. The
    start of each interval must refer to the analysis.
    """
    date_ini = time_arg.start
    date_end = time_arg.stop
    interval = timedelta(hours=3)

    results = []
    current = date_ini

    if date_ini == date_end:
        results.append(slice(current, current))
        return results

    while current < date_end:
        date_next = current + interval
        results.append(slice(current, date_next))
        current = date_next

    return results
