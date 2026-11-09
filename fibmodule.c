#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include "fib.h"

/* Wrapper: Python-callable version of CFib */
static PyObject *py_CFib(PyObject *self, PyObject *args) {
    int n;
    if (!PyArg_ParseTuple(args, "i", &n)) {
        return NULL;  /* TypeError raised automatically */
    }
    int result = CFib(n);
    return PyLong_FromLong(result);
}

/* Method table — lists every function exposed to Python */
static PyMethodDef FibMethods[] = {
    {"CFib", py_CFib, METH_VARARGS, "Calculate the n-th Fibonacci number using C."},
    {NULL, NULL, 0, NULL}  /* sentinel */
};

/* Module definition */
static struct PyModuleDef fibmodule = {
    PyModuleDef_HEAD_INIT,
    "fib",        /* module name: used in `import fib` */
    NULL,         /* module docstring (optional) */
    -1,           /* per-interpreter state size (-1 = global state) */
    FibMethods
};

/* Called by Python when the module is imported */
PyMODINIT_FUNC PyInit_fib(void) {
    return PyModule_Create(&fibmodule);
}
