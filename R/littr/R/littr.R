#' Read PDF pages for a citekey (via literature_mcp pdf_reader)
#'
#' @param citekey Bibliography citekey.
#' @param bib Path to `.bib` file.
#' @param pages Optional integer vector of 1-based page numbers.
#' @param repo_root literature-llm repo root.
#' @return List with PDF text content by page.
#' @export
lit_read_pdf <- function(citekey, bib, pages = NULL, repo_root = littr_repo_root()) {
  resolved <- lit_resolve(citekey, bib = bib, repo_root = repo_root)
  pdf_path <- resolved$pdf_path
  if (is.null(pdf_path) || !file.exists(pdf_path)) {
    stop("PDF not found for citekey: ", citekey, call. = FALSE)
  }
  pages_arg <- if (is.null(pages)) "None" else paste0("[", paste(pages, collapse = ","), "]")
  script <- sprintf(
    "from literature_mcp.pdf_reader import read_pdf; import json; print(json.dumps(read_pdf(%s, pages=%s)))",
    jsonlite::toJSON(pdf_path, auto_unbox = TRUE),
    pages_arg
  )
  tmp <- tempfile(fileext = ".json")
  on.exit(unlink(tmp), add = TRUE)
  uv <- Sys.which("uv")
  status <- system2(
    uv,
    args = c("--directory", repo_root, "run", "python", "-c", script),
    stdout = tmp,
    stderr = FALSE,
    env = c(Sys.getenv(), paste0("UV_CACHE_DIR=", file.path(repo_root, ".uv-cache")))
  )
  if (status != 0) {
    stop("PDF read failed for citekey: ", citekey, call. = FALSE)
  }
  jsonlite::fromJSON(tmp, simplifyVector = TRUE)
}

#' Resolve a citekey via bib_resolver.py
#'
#' @param citekey Bibliography citekey.
#' @param bib Path to Better BibTeX `.bib` file.
#' @param repo_root Path to literature-llm repository (auto-detected by default).
#' @return Named list with metadata and `pdf_path`.
#' @export
lit_resolve <- function(citekey, bib, repo_root = littr_repo_root()) {
  out <- .littr_run(
    c("resolve", citekey, "--bib", normalizePath(bib, winslash = "/", mustWork = TRUE)),
    repo_root = repo_root
  )
  if (!isTRUE(out$success)) {
    stop(out$error %||% paste("Failed to resolve citekey:", citekey), call. = FALSE)
  }
  out
}

#' Search bib entries by title, author, or keywords
#'
#' @param query Search string.
#' @param bib Path to `.bib` file.
#' @param repo_root literature-llm repo root.
#' @return Character vector of matching citekeys (tab-separated title in names).
#' @export
lit_bib_search <- function(query, bib, repo_root = littr_repo_root()) {
  tmp <- tempfile(fileext = ".txt")
  on.exit(unlink(tmp), add = TRUE)
  status <- .littr_run_raw(
    c("search", query, "--bib", normalizePath(bib, winslash = "/", mustWork = TRUE)),
    repo_root = repo_root,
    stdout = tmp
  )
  if (status != 0) {
    stop("bib search failed", call. = FALSE)
  }
  lines <- readLines(tmp, warn = FALSE)
  if (!length(lines)) {
    return(character())
  }
  parts <- strsplit(lines, "\t", fixed = TRUE)
  keys <- vapply(parts, `[[`, character(1), 1)
  titles <- vapply(parts, function(x) if (length(x) > 1) x[[2]] else "", character(1))
  stats::setNames(keys, titles)
}

#' List all citekeys in a bib file
#'
#' @param bib Path to `.bib` file.
#' @param repo_root literature-llm repo root.
#' @return Character vector of citekeys.
#' @export
lit_list_citekeys <- function(bib, repo_root = littr_repo_root()) {
  tmp <- tempfile(fileext = ".txt")
  on.exit(unlink(tmp), add = TRUE)
  status <- .littr_run_raw(
    c("list", "--bib", normalizePath(bib, winslash = "/", mustWork = TRUE)),
    repo_root = repo_root,
    stdout = tmp
  )
  if (status != 0) {
    stop("bib list failed", call. = FALSE)
  }
  readLines(tmp, warn = FALSE)
}

#' Return path to literature-llm repository
#'
#' @param path Optional explicit repo root.
#' @return Normalized path.
#' @export
littr_repo_root <- function(path = Sys.getenv("LITERATURE_LLM_ROOT", unset = NA)) {
  if (!is.na(path) && nzchar(path)) {
    return(normalizePath(path, winslash = "/", mustWork = TRUE))
  }
  # Development layout: literature-llm/R/littr/R/littr.R
  here <- normalizePath(getwd(), winslash = "/", mustWork = FALSE)
  candidates <- c(
    here,
    normalizePath(file.path(here, ".."), winslash = "/", mustWork = FALSE),
    normalizePath(file.path(here, "../.."), winslash = "/", mustWork = FALSE),
    normalizePath(file.path(here, "../../.."), winslash = "/", mustWork = FALSE),
    "d:/github-follow/literature-llm"
  )
  for (candidate in unique(candidates)) {
    if (file.exists(file.path(candidate, "bib_resolver.py"))) {
      return(normalizePath(candidate, winslash = "/", mustWork = TRUE))
    }
  }
  stop(
    "Set LITERATURE_LLM_ROOT to the literature-llm repository path.",
    call. = FALSE
  )
}

#' @keywords internal
#' @noRd
`%||%` <- function(x, y) if (is.null(x)) y else x

#' @keywords internal
#' @noRd
.littr_run <- function(args, repo_root = littr_repo_root()) {
  tmp <- tempfile(fileext = ".json")
  on.exit(unlink(tmp), add = TRUE)
  status <- .littr_run_raw(args, repo_root = repo_root, stdout = tmp)
  if (status != 0) {
    stop("bib_resolver command failed", call. = FALSE)
  }
  jsonlite::fromJSON(tmp, simplifyVector = TRUE)
}

#' @keywords internal
#' @noRd
.littr_run_raw <- function(args, repo_root, stdout) {
  uv <- Sys.which("uv")
  if (!nzchar(uv)) {
    stop("uv not found on PATH", call. = FALSE)
  }
  env <- c(
    paste0("UV_CACHE_DIR=", file.path(repo_root, ".uv-cache"))
  )
  status <- system2(
    uv,
    args = c(
      "--directory", repo_root,
      "run", "python", "bib_resolver.py",
      args
    ),
    stdout = stdout,
    stderr = FALSE,
    env = c(Sys.getenv(), env)
  )
  if (is.null(status)) {
    stop("Failed to run uv", call. = FALSE)
  }
  status
}
