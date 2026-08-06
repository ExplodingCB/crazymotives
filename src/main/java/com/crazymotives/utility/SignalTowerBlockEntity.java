package com.crazymotives.utility;

import com.crazymotives.CrazymotivesMod;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;

import java.util.HashSet;
import java.util.Set;

/**
 * Keeps a corridor of chunks force-loaded so that high-speed minecart
 * routes work reliably in survival. The tower is <em>always active</em>
 * once placed; chunk tickets are released only when the block is broken
 * or its chunk unloads.
 *
 * <p>Radius is controlled by {@link #RADIUS_CHUNKS}. If
 * {@code CrazymotivesConfig} is available the radius can be made
 * configurable in the future.
 */
public class SignalTowerBlockEntity extends BlockEntity {

	/** Chunks within this Manhattan distance (in chunk coords) are kept loaded. */
	public static final int RADIUS_CHUNKS = 2;

	private final Set<ChunkPos> forcedChunks = new HashSet<>();

	public SignalTowerBlockEntity(BlockPos pos, BlockState state) {
		super(ModUtility.SIGNAL_TOWER_BLOCK_ENTITY, pos, state);
	}

	// ---- lifecycle ----

	@Override
	public void setLevel(Level level) {
		super.setLevel(level);
		if (level instanceof ServerLevel) {
			forceLoad(true);
		}
	}

	@Override
	public void setRemoved() {
		super.setRemoved();
		releaseAll();
	}

	@Override
	public void clearRemoved() {
		super.clearRemoved();
		// Re-acquire tickets if the BE was revived (e.g. chunk reload).
		if (level instanceof ServerLevel) {
			forceLoad(true);
		}
	}

	// ---- chunk forcing ----

	private void forceLoad(boolean add) {
		if (!(level instanceof ServerLevel serverLevel)) {
			return;
		}

		ChunkPos center = ChunkPos.containing(worldPosition);
		for (int dx = -RADIUS_CHUNKS; dx <= RADIUS_CHUNKS; dx++) {
			for (int dz = -RADIUS_CHUNKS; dz <= RADIUS_CHUNKS; dz++) {
				ChunkPos cp = new ChunkPos(center.x() + dx, center.z() + dz);
				if (add) {
					serverLevel.setChunkForced(cp.x(), cp.z(), true);
					forcedChunks.add(cp);
				} else {
					serverLevel.setChunkForced(cp.x(), cp.z(), false);
				}
			}
		}

		if (!add) {
			forcedChunks.clear();
		}
	}

	private void releaseAll() {
		if (!forcedChunks.isEmpty() && level instanceof ServerLevel serverLevel) {
			for (ChunkPos cp : forcedChunks) {
				serverLevel.setChunkForced(cp.x(), cp.z(), false);
			}
			forcedChunks.clear();
		}
	}
}
