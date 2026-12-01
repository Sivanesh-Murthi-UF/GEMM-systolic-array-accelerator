# Contributing

Thank you for your interest in this project. Bug reports, questions and small improvements are all welcome.

## Reporting a problem

Open an issue and include the following:

1. **What you ran.** The exact command and the folder you ran it from.
2. **What happened.** The full error message or unexpected output, pasted as text, not a screenshot.
3. **Your setup.** Operating system, Python version, and for simulation problems, your gem5 version and RISC-V compiler (`riscv64-linux-gnu-g++ --version`).
4. **What you expected.** For example, "the sweep should finish with 63 verified runs".

## Suggesting a change

1. Fork the repository and create a branch for your change.
2. Keep the change focused on one problem.
3. Test it before opening a pull request:
   - **Plotting or analysis scripts:** rerun the replot commands in the README and check that the plots still appear.
   - **RTL:** run both testbenches and confirm `RTL_TOP_PASS` and `FPGA_WRAPPER_PASS`.
   - **gem5 device or host software:** rebuild and run at least one small configuration.
4. Open a pull request that explains what changed and why, and how you tested it.

## Saved results

The CSV files and run folders under `eel5764/results/` and `eel5764-cpu-accel/runs/full_check/` are the results reported in the final report. Please don't overwrite them in a pull request. Write new runs to a new folder, for example `--out runs/my_sweep`.

By contributing, you agree that your contribution is released under the project's [MIT License](LICENSE).
