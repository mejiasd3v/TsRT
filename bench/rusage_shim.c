/*
 * Minimal wait4(2) + CLOCK_MONOTONIC launcher used by bench/bench.py so that
 * ru_maxrss reflects the benchmarked executable instead of Python's parent RSS.
 *
 * Usage:
 *   bench-rusage METRICS_FILE OUT_FILE ERR_FILE EXE [ARG...]
 */
#define _POSIX_C_SOURCE 200809L
#define _DEFAULT_SOURCE

#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static uint64_t timespec_ns(const struct timespec *ts) {
    return (uint64_t)ts->tv_sec * 1000000000ULL + (uint64_t)ts->tv_nsec;
}

static uint64_t timeval_us(const struct timeval *tv) {
    return (uint64_t)tv->tv_sec * 1000000ULL + (uint64_t)tv->tv_usec;
}

int main(int argc, char **argv) {
    if (argc < 5) {
        fprintf(stderr, "usage: %s METRICS_FILE OUT_FILE ERR_FILE EXE [ARG...]\n", argv[0]);
        return 2;
    }

    const char *metrics_path = argv[1];
    const char *out_path = argv[2];
    const char *err_path = argv[3];
    const char *exe_path = argv[4];

    int out_fd = open(out_path, O_WRONLY | O_CREAT | O_TRUNC, 0600);
    if (out_fd < 0) {
        fprintf(stderr, "bench-rusage: open %s: %s\n", out_path, strerror(errno));
        return 2;
    }
    int err_fd = open(err_path, O_WRONLY | O_CREAT | O_TRUNC, 0600);
    if (err_fd < 0) {
        fprintf(stderr, "bench-rusage: open %s: %s\n", err_path, strerror(errno));
        close(out_fd);
        return 2;
    }

    struct timespec t0, t1;
    if (clock_gettime(CLOCK_MONOTONIC, &t0) != 0) {
        fprintf(stderr, "bench-rusage: clock_gettime: %s\n", strerror(errno));
        close(out_fd);
        close(err_fd);
        return 2;
    }

    pid_t pid = fork();
    if (pid < 0) {
        fprintf(stderr, "bench-rusage: fork: %s\n", strerror(errno));
        close(out_fd);
        close(err_fd);
        return 2;
    }
    if (pid == 0) {
        if (dup2(out_fd, STDOUT_FILENO) < 0 || dup2(err_fd, STDERR_FILENO) < 0) {
            _exit(126);
        }
        close(out_fd);
        close(err_fd);
        execv(exe_path, argv + 4);
        _exit(127);
    }

    close(out_fd);
    close(err_fd);

    int status = 0;
    struct rusage ru;
    memset(&ru, 0, sizeof(ru));
    while (wait4(pid, &status, 0, &ru) < 0) {
        if (errno != EINTR) {
            fprintf(stderr, "bench-rusage: wait4: %s\n", strerror(errno));
            return 2;
        }
    }

    if (clock_gettime(CLOCK_MONOTONIC, &t1) != 0) {
        fprintf(stderr, "bench-rusage: clock_gettime: %s\n", strerror(errno));
        return 2;
    }

    int exit_code = 128;
    if (WIFEXITED(status)) {
        exit_code = WEXITSTATUS(status);
    } else if (WIFSIGNALED(status)) {
        exit_code = 128 + WTERMSIG(status);
    }

    FILE *mf = fopen(metrics_path, "w");
    if (!mf) {
        fprintf(stderr, "bench-rusage: fopen %s: %s\n", metrics_path, strerror(errno));
        return 2;
    }
    fprintf(mf, "exit=%d\n", exit_code);
    fprintf(mf, "wall_ns=%llu\n", (unsigned long long)(timespec_ns(&t1) - timespec_ns(&t0)));
    fprintf(mf, "user_us=%llu\n", (unsigned long long)timeval_us(&ru.ru_utime));
    fprintf(mf, "sys_us=%llu\n", (unsigned long long)timeval_us(&ru.ru_stime));
    fprintf(mf, "maxrss_kib=%ld\n", ru.ru_maxrss);
    if (fclose(mf) != 0) {
        fprintf(stderr, "bench-rusage: fclose %s: %s\n", metrics_path, strerror(errno));
        return 2;
    }
    return 0;
}
