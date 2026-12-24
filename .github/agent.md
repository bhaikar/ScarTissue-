# GitHub automation

## Purpose

This folder contains repository automation. [Workflows](workflows/agent.md) verify clean checkouts of each part. The Part B job prepares a separate Part A environment to run the offline Hindsight worker. Keep tests independent from live Hindsight and Groq accounts. Keep repository permissions minimal.

## Current checkpoint

Phase 6.1. Part B can run the Hindsight adapter and SDK with a local transport. All 83 backend tests and an offline browser rehearsal passed. Live use remains disabled.
