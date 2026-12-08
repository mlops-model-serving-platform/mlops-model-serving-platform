#!/bin/bash
set -e
(cd api && python -m pytest)
(cd inference && python -m pytest)
