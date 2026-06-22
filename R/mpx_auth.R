#' Sync Mathpix Snip token via Python (reads project .Renviron).
#'
#' @param repo_root literature-llm repository root.
#' @return Invisibly TRUE on success.
#' @export
mpx_sync_token <- function(repo_root = NULL) {
  if (is.null(repo_root)) {
    repo_root <- Sys.getenv("LITERATURE_LLM_ROOT", unset = "")
    if (!nzchar(repo_root)) {
      repo_root <- normalizePath(getwd(), winslash = "/", mustWork = FALSE)
    }
  }
  repo_root <- normalizePath(repo_root, winslash = "/", mustWork = TRUE)
  uv <- Sys.which("uv")
  if (!nzchar(uv)) {
    stop("uv not found on PATH; install uv to sync Mathpix token.", call. = FALSE)
  }
  status <- system2(
    uv,
    args = c(
      "--directory", repo_root,
      "run", "python", "-m", "literature_mcp.mpx_auth", "sync"
    ),
    stdout = TRUE,
    stderr = TRUE,
    env = c(
      Sys.getenv(),
      paste0("LITERATURE_LLM_ROOT=", repo_root),
      paste0("UV_CACHE_DIR=", file.path(repo_root, ".uv-cache"))
    )
  )
  if (attr(status, "status") != 0) {
    stop(
      "mpx_sync_token failed:\n",
      paste(status, collapse = "\n"),
      call. = FALSE
    )
  }
  message(paste(status, collapse = "\n"))
  invisible(TRUE)
}
