# Changelog

All notable changes to this project will be documented in this file.

## [Unreleased]

### Added
- Five discovery agents (problem, scouts, translator, predictor, skeptic) with their reasoning shown live.
- Time test: hide everything after a chosen year and see whether the agents still find the field behind a real breakthrough.
- Saved runs, rate limits, and protection of the server's AI keys.

### Changed
- New dark interface without a sidebar.
- Runs are faster, and paper sources that ask for a pause are left alone until it is over.
- AI models updated: the old Gemini default no longer exists.
- On Vercel a run may now take 300 seconds, the current limit of every plan.

### Fixed
- No invented papers; counts that could not be fetched are shown as unknown.
- With a cutoff year, the AI can no longer slip in later ideas.
- A finished run is no longer lost when a paper has a full publication date.
- Settings from `.env` are read, and copying `.env.example` no longer stops the backend from starting.

## [0.1.0] - Phase 6 - 2026-07-31

### Added
- **One-Click Demo Mode**: Automatically fills query, triggers workflow execution, animates graph, and transitions directly to the Workspace to demonstrate the full pipeline.
- **Table of Contents**: Added a sticky TOC sidebar to the Research Workspace for easy document navigation.
- **Graph MiniMap**: Added a MiniMap to the Knowledge Graph to help users navigate complex topologies.

### Changed
- **Dashboard**: Upgraded from skeleton placeholders to a premium control center with recent workflow mock data and glowing micro-interactions.
- **Performance**: Implemented `React.lazy` and `Suspense` across the frontend for optimal code-splitting and loading speeds.
- **Workflow Animations**: Nodes now pulse actively when running, and edges glow dynamically to visualize the directed execution sequence.
- **UI Polish**: Applied Framer Motion transitions, responsive adjustments, and unified typography across Landing, Dashboard, and Workspace.

### Fixed
- Re-architected frontend data bindings to ensure smooth automated transitions without race conditions.
- Strict Typescript resolutions across all components.
