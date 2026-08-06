package com.crazymotives.station;

import java.util.List;

import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.world.entity.vehicle.minecart.AbstractMinecart;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.storage.ValueInput;
import net.minecraft.world.level.storage.ValueOutput;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;

/**
 * Per-tick brain of a {@link StationBlock}. Only stations have one of these, so
 * the cost scales with the number of placed stations, not with world size.
 */
public class StationBlockEntity extends BlockEntity {

	/** How hard a released cart is kicked, in blocks/tick. */
	public static final double LAUNCH_SPEED = 0.35;
	/** Only look for carts every N ticks while nothing is parked. */
	private static final int IDLE_SCAN_PERIOD = 4;

	private boolean holding;
	private int cooldown;

	public StationBlockEntity(BlockPos pos, BlockState state) {
		super(ModStation.STATION_BLOCK_ENTITY, pos, state);
	}

	public boolean isHolding() {
		return this.holding;
	}

	@Override
	protected void saveAdditional(ValueOutput output) {
		super.saveAdditional(output);
		output.putBoolean("Holding", this.holding);
	}

	@Override
	protected void loadAdditional(ValueInput input) {
		super.loadAdditional(input);
		this.holding = input.getBooleanOr("Holding", false);
	}

	/** Every block position a station watches: straight above it and the four horizontal neighbours. */
	private static boolean watches(BlockPos station, BlockPos cart) {
		if (cart.equals(station.above())) {
			return true;
		}
		if (cart.getY() != station.getY()) {
			return false;
		}
		int dx = cart.getX() - station.getX();
		int dz = cart.getZ() - station.getZ();
		return Math.abs(dx) + Math.abs(dz) == 1;
	}

	public static void serverTick(Level level, BlockPos pos, BlockState state, StationBlockEntity station) {
		boolean powered = state.getValue(StationBlock.POWERED);

		if (!powered && !station.holding && station.cooldown-- > 0) {
			return;
		}
		station.cooldown = IDLE_SCAN_PERIOD;

		AABB search = new AABB(
				pos.getX() - 1.0, pos.getY(), pos.getZ() - 1.0,
				pos.getX() + 2.0, pos.getY() + 2.0, pos.getZ() + 2.0);
		List<AbstractMinecart> carts = level.getEntitiesOfClass(AbstractMinecart.class, search,
				cart -> watches(pos, cart.blockPosition()));

		boolean nowHolding = false;
		if (!carts.isEmpty()) {
			if (powered) {
				Direction facing = state.getValue(StationBlock.FACING);
				Vec3 impulse = new Vec3(facing.getStepX() * LAUNCH_SPEED, 0.0, facing.getStepZ() * LAUNCH_SPEED);
				for (AbstractMinecart cart : carts) {
					Vec3 v = cart.getDeltaMovement();
					cart.setDeltaMovement(impulse.x, v.y, impulse.z);
					cart.hurtMarked = true;
				}
			} else {
				for (AbstractMinecart cart : carts) {
					Vec3 v = cart.getDeltaMovement();
					if (v.x != 0.0 || v.z != 0.0) {
						cart.setDeltaMovement(0.0, v.y, 0.0);
						cart.hurtMarked = true;
					}
				}
				nowHolding = true;
			}
		}

		if (nowHolding != station.holding) {
			station.holding = nowHolding;
			station.setChanged();
			level.updateNeighbourForOutputSignal(pos, state.getBlock());
		}
	}
}
