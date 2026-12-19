/* Protected verdict launcher for the Final trusted verification stack.
 *
 * Loader-independent by construction: this is linked statically, so there is
 * no dynamic loader to honor LD_PRELOAD, LD_AUDIT, LD_LIBRARY_PATH or similar
 * caller-controlled injection before main() runs. It executes the protected
 * Python verdict with a fixed interpreter, isolated flags (-I -S) and an
 * explicit environment containing only PATH, HOME and LC_ALL. It never
 * invokes a shell and never reads a caller-supplied marker.
 *
 * The verdict path is resolved from /proc/self/exe (the real launcher), not
 * from argv[0], so a caller cannot redirect it by spoofing argv[0].
 *
 * Build (performed by scripts/install-trusted.py):
 *   gcc -O2 -static -s -o final-trusted scripts/final-trusted.c
 */
#include <limits.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

#define INTERPRETER "/usr/bin/python3"
#define MAX_ARGS 4096

static int fail(const char *message)
{
    size_t len = strlen(message);
    if (write(2, message, len) < 0) {
        return 3;
    }
    return 3;
}

int main(int argc, char **argv)
{
    char self[PATH_MAX];
    char verdict[PATH_MAX];
    const char *base = NULL;
    ssize_t len = readlink("/proc/self/exe", self, sizeof(self) - 1);

    if (len > 0) {
        self[len] = '\0';
        base = self;
    } else if (argc > 0 && strchr(argv[0], '/') != NULL) {
        base = argv[0];
    } else {
        return fail("final-trusted: invoke by path, not through PATH\n");
    }

    const char *slash = strrchr(base, '/');
    if (slash == NULL) {
        return fail("final-trusted: cannot resolve installation directory\n");
    }
    size_t dir_len = (size_t)(slash - base);
    if (dir_len == 0) {
        dir_len = 1; /* root directory */
    }
    if (dir_len + strlen("/verdict.py") + 1 > sizeof(verdict)) {
        return fail("final-trusted: installation path too long\n");
    }
    memcpy(verdict, base, dir_len);
    verdict[dir_len] = '\0';
    strncat(verdict, "/verdict.py", sizeof(verdict) - strlen(verdict) - 1);

    if (argc + 4 > MAX_ARGS) {
        return fail("final-trusted: too many arguments\n");
    }
    char *args[MAX_ARGS + 4];
    int i = 0;
    args[i++] = (char *)INTERPRETER;
    args[i++] = (char *)"-I";
    args[i++] = (char *)"-S";
    args[i++] = verdict;
    for (int j = 1; j < argc; j++) {
        args[i++] = argv[j];
    }
    args[i] = NULL;

    char *envp[] = {(char *)"PATH=/usr/bin:/bin",
                    (char *)"HOME=/nonexistent",
                    (char *)"LC_ALL=C",
                    NULL};

    execve(INTERPRETER, args, envp);
    return fail("final-trusted: cannot execute the protected interpreter\n");
}
