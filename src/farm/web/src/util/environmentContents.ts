import type { CropPublic, EnvironmentPublic, PlantPublic } from '@/api/types.gen';

export interface EnvironmentContents {
  crops: CropPublic[];
  plants: PlantPublic[];
}

/**
 * Maps each active environment to its active crops and active plants.
 * A plant counts as in an environment when placed there directly or through a
 * crop assigned to that environment.
 */
export function buildEnvironmentContents(
  environments: EnvironmentPublic[],
  crops: CropPublic[],
  plants: PlantPublic[],
): Map<number, EnvironmentContents> {
  const contents = new Map<number, EnvironmentContents>();
  for (const environment of environments) {
    if (!environment.is_active) continue;
    contents.set(environment.id, { crops: [], plants: [] });
  }

  const activeCrops = crops.filter((crop) => crop.is_active);
  const activeCropsById = new Map(activeCrops.map((crop) => [crop.id, crop]));
  for (const crop of activeCrops) {
    if (crop.environment_id == null) continue;
    contents.get(crop.environment_id)?.crops.push(crop);
  }

  for (const plant of plants) {
    if (!plant.is_active) continue;
    const crop = plant.crop_id != null ? activeCropsById.get(plant.crop_id) : undefined;
    const environmentId = crop?.environment_id ?? plant.environment_id;
    if (environmentId == null) continue;
    contents.get(environmentId)?.plants.push(plant);
  }

  return contents;
}
