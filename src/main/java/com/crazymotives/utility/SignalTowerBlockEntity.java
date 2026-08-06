package com.crazymotives.utility;

import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;

/**
 * The chunk-loading half of a {@link SignalTowerBlock}.
 *
 * <p>Tickets are never taken in {@code setLevel}/{@code clearRemoved}: those run
 * while the chunk itself is still being loaded, and requesting more chunk loads
 * from inside a chunk-load callback is a reentrancy hazard. Acquisition happens
 * in {@link #serverTick}, i.e. during the normal world tick, which is also what
 * makes "released on power loss" fall out for free.
 *
 * <p>Consequence worth knowing: after a server restart a tower stays dormant
 * until its chunk ticks again (a player comes near, or a neighbouring tower's
 * ticket covers it). Chunk loaders that resurrect themselves out of an unloaded
 * chunk cannot be made leak-proof, so this mod does not try.
 */
public class SignalTowerBlockEntity extends BlockEntity {

	/** Chunks within this Chebyshev distance (in chunk coords) are kept entity-ticking. */
	public static final int RADIUS_CHUNKS = 2;

	public SignalTowerBlockEntity(BlockPos pos, BlockState state) {
		super(ModUtility.SIGNAL_TOWER_BLOCK_ENTITY, pos, state);
	}

	/**
	 * Runs every tick while the tower's chunk ticks. Cheap: one map lookup when
	 * nothing changes ({@link SignalTowerTickets#acquire} is idempotent).
	 */
	public static void serverTick(Level level, BlockPos pos, BlockState state, SignalTowerBlockEntity tower) {
		if (!(level instanceof ServerLevel serverLevel)) {
			return;
		}
		if (SignalTowerBlock.isRunning(state)) {
			SignalTowerTickets.acquire(serverLevel, pos, RADIUS_CHUNKS);
		} else {
			SignalTowerTickets.release(serverLevel, pos);
		}
	}

	/** Block broken, replaced, or its chunk unloaded - either way, stop paying for chunks. */
	@Override
	public void setRemoved() {
		super.setRemoved();
		if (this.level instanceof ServerLevel serverLevel) {
			SignalTowerTickets.release(serverLevel, this.worldPosition);
		}
	}
}
