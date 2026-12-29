from unittest.mock import (
    MagicMock,
    patch,
)

import pytest

from pullbug.bug import Pullbug


@patch("pullbug.bug.Pullbug.send_messages")
@patch("logging.Logger.info")
def test_run_pull_requests(mock_logger, mock_send_messages, mock_pull_request):
    mock_pull_request.draft = False
    mock_pull_request.user.login = "mock-user"
    mock_pull_request.user.html_url = "https://github.com/mock-user"
    mock_pull_request.get_review_requests.return_value = ([], [])
    mock_pull_request.get_reviews.return_value = []
    repo = MagicMock()
    repo.get_pulls.return_value = [mock_pull_request]
    bug = Pullbug(
        github_owner="justintime50",
        github_token="123",
        github_context="users",
        pulls=True,
        quiet=True,
    )
    bug.github_instance = MagicMock()
    bug.github_instance.get_user.return_value.get_repos.return_value = [repo]

    bug.run()

    mock_logger.assert_called()
    mock_send_messages.assert_called_once()
    slack_messages, discord_messages = mock_send_messages.call_args.args
    assert "The following GitHub pull requests still need your help!" in slack_messages[0]
    assert mock_pull_request.title in slack_messages[1]
    assert mock_pull_request.title in discord_messages[1]


@patch("pullbug.bug.Pullbug.get_pull_requests", return_value=[])
@patch("pullbug.bug.Pullbug.get_repos")
@patch("logging.Logger.info")
def test_run_no_pull_requests(mock_logger, mock_get_repos, mock_pull_request):
    Pullbug(
        github_owner="justintime50",
        github_token="123",
        github_context="users",
        pulls=True,
    ).run()

    mock_get_repos.assert_called_once()
    mock_pull_request.assert_called_once()
    assert mock_logger.call_count == 4


@patch("pullbug.bug.Pullbug.send_messages")
@patch("logging.Logger.info")
def test_run_issues(mock_logger, mock_send_messages, mock_issue):
    mock_issue.pull_request = None
    repo = MagicMock()
    repo.get_issues.return_value = [mock_issue]
    bug = Pullbug(
        github_owner="justintime50",
        github_token="123",
        github_context="users",
        issues=True,
        quiet=True,
    )
    bug.github_instance = MagicMock()
    bug.github_instance.get_user.return_value.get_repos.return_value = [repo]

    bug.run()

    mock_logger.assert_called()
    mock_send_messages.assert_called_once()
    slack_messages, discord_messages = mock_send_messages.call_args.args
    assert "The following GitHub issues still need your help!" in slack_messages[0]
    assert mock_issue.title in slack_messages[1]
    assert mock_issue.title in discord_messages[1]


@patch("pullbug.bug.Pullbug.get_issues", return_value=[])
@patch("pullbug.bug.Pullbug.get_repos")
@patch("logging.Logger.info")
def test_run_no_issues(mock_logger, mock_get_repos, mock_issues):
    Pullbug(
        github_owner="justintime50",
        github_token="123",
        github_context="users",
        issues=True,
    ).run()

    mock_get_repos.assert_called_once()
    mock_issues.assert_called_once()
    assert mock_logger.call_count == 4


@patch("woodchips.Logger")
def test_setup_logger(mock_logger):
    Pullbug(
        github_owner="justintime50",
    ).setup_logger()

    mock_logger.assert_called_once()


@pytest.mark.parametrize(
    "pulls, issues, github_token, discord, discord_url, slack, slack_token, slack_channel",
    [
        # No pulls (side-effect of testing no github_token)
        (False, False, None, False, False, False, False, False),
        # Discord but no url
        (True, False, "123", True, False, False, False, False),
        # Slack but no token
        (True, False, "123", False, False, True, False, False),
        # Slack, token, but no channel
        (True, False, "123", False, False, True, "123", False),
    ],
)
@patch("pullbug.bug.Pullbug.get_issues")
@patch("pullbug.bug.Pullbug.get_repos")
@patch("logging.Logger.critical")
def test_run_missing_required_cli_params(
    mock_logger,
    mock_get_repos,
    mock_issues,
    pulls,
    issues,
    github_token,
    discord,
    discord_url,
    slack,
    slack_token,
    slack_channel,
):
    with pytest.raises(ValueError):
        Pullbug(
            github_owner="justintime50",
            github_token=github_token,
            pulls=pulls,
            issues=issues,
            discord=discord,
            discord_url=discord_url,
            slack=slack,
            slack_token=slack_token,
            slack_channel=slack_channel,
        ).run()

    # throw_missing_error should get called which logs a critical error
    mock_logger.assert_called_once()


@pytest.mark.parametrize("context", ["users", "orgs"])
@pytest.mark.parametrize(
    "repos, expected",
    [
        ("", ["Justintime50", "Other"]),
        (" Justintime50,", ["Justintime50"]),
    ],
)
@patch("pullbug.bug.Github")
@patch("logging.Logger.info")
def test_get_repos(mock_logger, mock_github_instance, context, repos, expected):
    first = MagicMock()
    first.name = "Justintime50"
    second = MagicMock()
    second.name = "Other"
    client = mock_github_instance.return_value
    get_owner = client.get_user if context == "users" else client.get_organization
    get_owner.return_value.get_repos.return_value = [first, second]

    bug = Pullbug(
        github_owner="justintime50",
        github_context=context,
        repos=repos,
    )

    assert [repo.name for repo in bug.get_repos()] == expected
    get_owner.assert_called_once_with("justintime50")
    get_owner.return_value.get_repos.assert_called_once_with()
    assert mock_logger.call_count == 2


@patch("logging.Logger.info")
def test_get_pull_requests(mock_logger, mock_pull_request):
    first = MagicMock()
    second = MagicMock()
    empty = MagicMock()
    other = MagicMock()
    first.get_pulls.return_value = [mock_pull_request]
    second.get_pulls.return_value = [other]
    empty.get_pulls.return_value = []

    pull_requests = Pullbug(
        github_owner="justintime50",
        github_state="closed",
    ).get_pull_requests(repos=[first, empty, second])

    assert pull_requests == [mock_pull_request, other]
    for repo in (first, empty, second):
        repo.get_pulls.assert_called_once_with(state="closed")
    assert mock_logger.call_count == 2


@patch("logging.Logger.info")
def test_get_issues(mock_logger, mock_issue):
    first = MagicMock()
    second = MagicMock()
    mock_issue.pull_request = None
    first.get_issues.return_value = [mock_issue, MagicMock()]
    second.get_issues.return_value = []

    issues = Pullbug(
        github_owner="justintime50",
    ).get_issues(repos=[first, second])

    assert issues == [mock_issue]
    for repo in (first, second):
        repo.get_issues.assert_called_once_with(state="open")
    assert mock_logger.call_count == 2


@pytest.mark.parametrize("drafts", [False, True])
@patch("pullbug.bug.prepare_pulls_message", return_value=("slack", "discord"))
def test_iterate_pull_requests(mock_prepare_pulls_message, mock_pull_request, drafts):
    approved = MagicMock()
    changes_requested = MagicMock()
    dismissed = MagicMock()
    mock_pull_request.draft = False
    draft = MagicMock(draft=True)
    draft.get_review_requests.return_value = ([], [])
    draft.get_reviews.return_value = []

    mock_pull_request.get_review_requests.return_value = (["user"], ["team"])
    mock_pull_request.get_reviews.return_value = [
        MagicMock(state="APPROVED", user=approved),
        MagicMock(state="CHANGES_REQUESTED", user=changes_requested),
        MagicMock(state="DISMISSED", user=dismissed),
        MagicMock(state="COMMENTED", user=MagicMock()),
    ]

    slack_messages, discord_messages = Pullbug(
        github_owner="justintime50",
        drafts=drafts,
    ).iterate_pull_requests(pull_requests=[mock_pull_request, draft])

    count = 2 if drafts else 1
    assert slack_messages == ["slack"] * count
    assert discord_messages == ["discord"] * count
    mock_prepare_pulls_message.assert_any_call(
        pull_request=mock_pull_request,
        reviewers=["user", "team"],
        users_who_approved=[approved],
        users_who_requested_changes=[changes_requested],
        users_who_were_dismissed=[dismissed],
        disable_descriptions=False,
    )


@patch("pullbug.bug.prepare_issues_message", return_value=("slack", "discord"))
def test_iterate_issues(mock_prepare_issues_message, mock_issue):
    slack_messages, discord_messages = Pullbug(
        github_owner="justintime50",
        disable_descriptions=True,
    ).iterate_issues(issues=[mock_issue])

    assert slack_messages == ["slack"]
    assert discord_messages == ["discord"]
    mock_prepare_issues_message.assert_called_once_with(mock_issue, True)


@patch("pullbug.bug.send_discord_message")
def test_send_messages_discord(mock_send_discord_message, mock_url):
    slack_messages = discord_messages = []

    Pullbug(
        github_owner="justintime50",
        discord=True,
        discord_url=mock_url,
    ).send_messages(slack_messages, discord_messages)

    mock_send_discord_message.assert_called_once_with(slack_messages, mock_url)


@patch("pullbug.bug.send_slack_message")
def test_send_messages_slack(mock_send_slack_message, mock_token, mock_channel):
    slack_messages = discord_messages = []

    Pullbug(
        github_owner="justintime50",
        slack=True,
        slack_token=mock_token,
        slack_channel=mock_channel,
    ).send_messages(slack_messages, discord_messages)

    mock_send_slack_message.assert_called_once_with(slack_messages, mock_token, mock_channel)


@patch("pullbug.bug.Pullbug.send_messages")
@patch("pullbug.bug.Pullbug.get_pull_requests")
@patch("pullbug.bug.Pullbug.get_repos")
@patch("logging.Logger.info")
def test_no_messages_when_quiet(mock_logger, mock_get_repos, mock_pull_request, mock_send_messages):
    """Tests that we do not send messages when the user passes the `quiet` flag."""
    Pullbug(
        github_owner="justintime50",
        github_token="123",
        github_context="users",
        pulls=True,
        issues=True,
        quiet=True,
    ).run()

    mock_get_repos.assert_called_once()
    mock_pull_request.assert_called_once()
    mock_logger.assert_called()
    mock_send_messages.assert_not_called()
