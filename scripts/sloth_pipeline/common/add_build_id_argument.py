"""Arguments that several commands have."""


def add_build_id_argument(parser):
    parser.add_argument("id", help="build ID, as 'sloth-pipeline list' shows it")
