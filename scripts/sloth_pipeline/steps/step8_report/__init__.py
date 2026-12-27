"""Step 8: show the result on GitHub Actions.

GitHub's machines have too little disk for a build, so the PC sends only the
result.  In this order (`ci` starts with report_ci_result):

  collect_results        what passed, with its log (`cd`: record_part)
  make_report            the parts, the title and the state
  send_result_to_github  hide what is private and push the files:
    find_private_values    the private values this PC knows
    write_report_files     the files; each log through make_log_public
                           (mask_private_values, then find_unmasked_values), and
                           the page from format_summary

print_background_run_info tells the user where all this can be seen.
"""
