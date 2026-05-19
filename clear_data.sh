#!/bin/bash

# Script to clear all existing data for a fresh start

echo "Clearing logs..."
rm -rf logs/*

echo "Clearing outputs..."
rm -rf outputs/*

echo "Clearing incoming data..."
rm -rf data/incoming/*

echo "Clearing feedback data..."
rm -rf data/feedback/*

echo "Clearing vector store..."
rm -rf vector_store/*

echo "Data clearing complete. Fresh start ready."