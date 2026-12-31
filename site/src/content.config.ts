import { defineCollection } from 'astro:content';
import { glob } from 'astro/loaders';
import { z } from 'astro/zod';

const pages = defineCollection({
  loader: glob({ pattern: '**/*.md', base: './src/content/pages' }),
  schema: z.object({
    title: z.string(),
    description: z.string(),
  }),
});

const releases = defineCollection({
  loader: glob({ pattern: '**/*.md', base: './src/content/releases' }),
  schema: z.object({
    title: z.string(),
    node_type: z.enum(['environment', 'plant']),
    protocol_version: z.number().int().min(0),
    build_seq: z.number().int().min(0),
    release_date: z.string(),
    zip: z.string(),
  }),
});

export const collections = { pages, releases };
