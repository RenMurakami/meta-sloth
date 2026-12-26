"""Step 8: show the result on GitHub Actions.

GitHub's machines have too little disk for a build, so the PC sends only the
result.  send_result_to_github is the start; `ci` starts with report_ci_result.  In this order:

  collect_results        what passed, with its log
  find_private_values    the private values this PC knows
  write_report_files     the files to send; each log through make_log_public
                         (mask_private_values, then find_unmasked_values), and
                         the page from format_summary
  send_result_to_github  push them
"""
