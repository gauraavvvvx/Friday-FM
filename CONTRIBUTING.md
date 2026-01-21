# Contributing to Friday FM

Thank you for your interest in contributing to Friday FM! This document provides guidelines and instructions for contributing.

## Getting Started

1. **Fork the repository** on GitHub
2. **Clone your fork** locally:
   ```bash
   git clone https://github.com/your-username/friday-shoutout-radio.git
   cd friday-shoutout-radio
   ```
3. **Set up development environment**:
   ```bash
   ./setup.sh
   source venv/bin/activate
   ```

## Development Workflow

### 1. Create a Branch

```bash
git checkout -b feature/your-feature-name
# or
git checkout -b fix/bug-description
```

Branch naming conventions:
- `feature/` - New features
- `fix/` - Bug fixes
- `docs/` - Documentation updates
- `refactor/` - Code refactoring
- `test/` - Test additions or updates

### 2. Make Changes

- Write clean, readable code
- Follow existing code style
- Add comments for complex logic
- Update documentation as needed

### 3. Write Tests

All new features and bug fixes should include tests:

```bash
# Run tests
pytest

# Run with coverage
pytest --cov=src --cov-report=html
```

Aim for >80% test coverage for new code.

### 4. Commit Changes

Write clear, descriptive commit messages:

```bash
git add .
git commit -m "Add feature: description of what you did"
```

Good commit message examples:
- `Add: DJ script generation with multiple shout-outs`
- `Fix: Audio normalization clipping issue`
- `Update: README with deployment instructions`
- `Refactor: Extract audio processing into separate module`

### 5. Push and Create Pull Request

```bash
git push origin feature/your-feature-name
```

Then create a Pull Request on GitHub with:
- Clear description of changes
- Reference to related issues (if any)
- Screenshots/examples (if applicable)

## Code Style Guidelines

### Python

- Follow PEP 8 style guide
- Use type hints where appropriate
- Maximum line length: 100 characters
- Use docstrings for functions and classes

Example:
```python
def process_audio(audio_path: str, normalize: bool = True) -> Dict:
    """
    Process audio file with normalization and compression

    Args:
        audio_path: Path to audio file
        normalize: Whether to apply normalization

    Returns:
        Dictionary with processed audio info

    Raises:
        AudioProcessorError: If processing fails
    """
    # Implementation here
```

### JavaScript

- Use ES6+ features
- Use meaningful variable names
- Add comments for complex logic
- Keep functions small and focused

### HTML/CSS

- Use semantic HTML5 tags
- Keep CSS organized by component
- Use CSS variables for theming
- Ensure responsive design

## Testing Guidelines

### Unit Tests

- Test individual functions in isolation
- Mock external dependencies (APIs, file system)
- Use descriptive test names

```python
def test_normalize_audio_increases_quiet_audio():
    """Test that normalization increases volume of quiet audio"""
    # Test implementation
```

### Integration Tests

- Test complete workflows
- Test API endpoints
- Test webhook interactions

### Manual Testing Checklist

Before submitting PR:
- [ ] Phone recording workflow works
- [ ] Episode production completes successfully
- [ ] Web player loads and plays audio
- [ ] All API endpoints return expected responses
- [ ] No console errors in browser
- [ ] Mobile responsive design works

## Documentation

Update documentation when:
- Adding new features
- Changing configuration options
- Modifying API endpoints
- Updating deployment process

Documentation locations:
- `README.md` - Main documentation
- `DEPLOYMENT.md` - Deployment guide
- Docstrings - Code documentation
- Comments - Complex logic explanation

## Issue Reporting

When reporting bugs, include:
- Clear description of the issue
- Steps to reproduce
- Expected vs. actual behavior
- Environment details (OS, Python version, etc.)
- Relevant log output
- Screenshots (if applicable)

Use issue templates when available.

## Feature Requests

When requesting features:
- Describe the use case
- Explain the benefit
- Suggest implementation approach (optional)
- Consider backward compatibility

## Code Review Process

All contributions go through code review:
1. Automated tests must pass
2. Code review by maintainer(s)
3. Address feedback and update PR
4. Final approval and merge

## Release Process

Maintainers handle releases:
1. Update version number
2. Update CHANGELOG
3. Create release tag
4. Deploy to production
5. Announce release

## Community Guidelines

- Be respectful and inclusive
- Provide constructive feedback
- Help others learn and grow
- Follow the Code of Conduct

## Questions?

- Check existing issues and discussions
- Review documentation thoroughly
- Ask in GitHub Discussions
- Contact maintainers

## Recognition

Contributors will be recognized in:
- README.md contributors section
- Release notes
- GitHub contributors page

Thank you for contributing to Friday FM! 🎙️
