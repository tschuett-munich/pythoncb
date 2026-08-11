def fibonacci(n):
    if n <= 1:
        return n

    return fibonacci(n - 1) + fibonacci(n - 2)

data = {
"name": "PythonCB",
"version": 2,
}

for i in range(10):
    value = fibonacci(i)
    if value % 2 == 0:
        print(f"{i}: {value} (gerade)")
    else:
        print(f"{i}: {value} (ungerade)")
