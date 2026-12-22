def script(**kwargs):
    def decorator(function):
        function.__scriptKwargs = kwargs
        return function
    return decorator
