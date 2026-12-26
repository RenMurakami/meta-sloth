"""Step 2: build it and keep the outputs.

In this order: create_build_record, tools/container/run_kas_in_container,
save_build_outputs (after Gate 1).
`ci` uses build_checked_out_commit instead: it runs the `build` of the commit itself.
"""
