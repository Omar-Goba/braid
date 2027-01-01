### ~~~ GLOBAL IMPORTS ~~~ ###
from datetime import datetime
import subprocess
import os

### ~~~ LOCAL IMPORTS ~~~ ###
from .paths import WorkspacePath


### ~~~ TYPE DEFINITION ~~~ ###
# None


### ~~~ FUNCTIONS ~~~ ###
def get_current_time() -> str:
    """
    Returns the current time as a string in the format "YYYY-MM-DD HH:MM:SS".
    Args:
        None
    Returns:
        str: The current time as a string.
    """
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def list_directory(path: WorkspacePath = ".") -> list[str]:
    """
    Returns a list of files and directories in the specified path.
    Args:
        path (str): The path to the directory. Defaults to the current directory.
    Returns:
        list[str]: A list of files and directories in the specified path.
    """
    return os.listdir(path)


def read_file(
    file_path: WorkspacePath,
    line_range: tuple[int, int] | None = None,
) -> str:
    """
    Reads the contents of a file and returns it as a string.
    Args:
        file_path (str): The path to the file.
        line_range (tuple[int, int] | None): A tuple specifying the range of lines to read (start, end).
            If None, reads the entire file. Defaults to None.
    Returns:
        str: The contents of the file.
    """
    with open(file_path, "r") as file:
        if line_range is None:
            return file.read()
        else:
            start, end = line_range
            lines = file.readlines()
            return "".join(lines[start:end])


def search_files(keyword: str, directory: WorkspacePath = ".") -> list[str]:
    """
    Searches for files in the specified directory that contain the given keyword.
    Args:
        keyword (str): The keyword to search for in file names.
        directory (str): The directory to search in. Defaults to the current directory.
    Returns:
        list[str]: A list of file names that contain the keyword.
    Raises:
        ValueError: If the specified directory is not valid.
    """
    if not os.path.isdir(directory):
        raise ValueError(f"{directory} is not a valid directory.")
    matching_files = []
    for root, _, files in os.walk(directory):
        for file in files:
            if keyword in file:
                matching_files.append(os.path.join(root, file))
    return matching_files


def search_content(keyword: str, directory: WorkspacePath = ".") -> list[str]:
    """
    Searches for files in the specified directory that contain the given keyword in
    their content.
    Args:
        keyword (str): The keyword to search for in file contents.
        directory (str): The directory to search in. Defaults to the current directory.
    Returns:
        list[str]: A list of file names that contain the keyword in their content.
    Raises:
        ValueError: If the specified directory is not valid.
    Remarks:
        This function reads the content of each file in the specified directory and its subdirectories.
        If a file cannot be decoded as UTF-8, it will be skipped.
    """
    if not os.path.isdir(directory):
        raise ValueError(f"{directory} is not a valid directory.")
    matching_files = []

    for root, _, files in os.walk(directory):
        for file in files:
            file_path = os.path.join(root, file)
            with open(file_path, "r", encoding="utf-8") as f:
                try:
                    content = f.read()
                except UnicodeDecodeError:
                    ## we skip on files that cannot be decoded as UTF-8 ##
                    continue
                if keyword in content:
                    matching_files.append(file_path)
    return matching_files


def git_status() -> str:
    """
    Returns the current git status as a string.
    Args:
        None
    Returns:
        str: The current git status.
    Exceptions:
        subprocess.CalledProcessError: If the git command fails.
    """
    result = subprocess.run(
        ["git", "status"], capture_output=True, text=True, check=True
    )
    return result.stdout


def git_diff() -> str:
    """
    Returns the current git diff as a string.
    Args:
        None
    Returns:
        str: The current git diff.
    Exceptions:
        subprocess.CalledProcessError: If the git command fails.
    """
    result = subprocess.run(["git", "diff"], capture_output=True, text=True, check=True)
    return result.stdout


def create_file(file_path: WorkspacePath, content: str) -> None:
    """
    Creates a new file with the specified content.
    Args:
        file_path (str): The path to the new file.
        content (str): The content to write to the new file.
    Returns:
        None
    Exceptions:
        OSError: If the file cannot be created or written to.
    """
    with open(file_path, "w") as file:
        file.write(content)


def edit_file(file_path: WorkspacePath, old_content: str, new_content: str) -> None:
    """
    Edits an existing file by replacing old content with new content.
    > old_content must match exactly once. Include sufficient surrounding lines to
      uniquely identify the intended occurrence. Preserve those surrounding lines in
      new_content.
    Args:
        file_path (str): The path to the file to be edited.
        old_content (str): The content to be replaced.
        new_content (str): The content to replace with.
    Returns:
        None
    Exceptions:
        OSError: If the file cannot be read or written to.
    """
    if not old_content:
        raise ValueError("old_content must not be empty.")
    with open(file_path, "r+", newline="") as file:
        content = file.read()
        first_occurrence_index = content.find(old_content)
        last_occurrence_index = content.rfind(old_content)

        if first_occurrence_index == -1:
            raise ValueError("old_content not found in the file.")

        if first_occurrence_index != last_occurrence_index:
            raise ValueError(
                "Multiple matches found. Retry with additional surrounding context to uniquely identify the intended occurrence."
            )
        updated_content = content.replace(old_content, new_content)
        file.seek(0)
        file.write(updated_content)
        file.truncate()


def delete_file(file_path: WorkspacePath) -> None:
    """
    Deletes the specified file.
    Args:
        file_path (str): The path to the file to be deleted.
    Returns:
        None
    Exceptions:
        OSError: If the file cannot be deleted.
    """
    os.remove(file_path)


#    __   _,_ /_ __,
#  _(_/__(_/_/_)(_/(_
#   _/_
#  (/
