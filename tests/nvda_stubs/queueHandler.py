eventQueue = object()


def queueFunction(queue, function, *args, **kwargs):
    function(*args, **kwargs)
