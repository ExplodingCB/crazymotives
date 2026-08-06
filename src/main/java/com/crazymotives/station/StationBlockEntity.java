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
 *
 * <p>Catching is <em>swept</em>, not point-in-box. A Crazymotives cart can move
 * 8+ blocks in a single tick, so a station that only looks at where a cart
 * <em>is</em> right now misses every fast cart - measured: a cart at 1.15
 * blocks/tick already sailed straight through. The station therefore tests the
 * volume the cart travelled through since last tick and, on a hit, snaps the
 * cart back onto the platform.
 */
public class StationBlockEntity extends BlockEntity {

	/** How hard a released cart is kicked, in blocks/tick. */
	public static final double LAUNCH_SPEED = 0.35;

	/**
	 * Longest single-tick jump a station will still catch. The global speed
	 * ceiling is 16 blocks/tick, so 20 covers every cart the mod can produce
	 * and still keeps the entity query cheap (one AABB lookup per tick).
	 */
	public static final double MAX_CATCH_SWEEP = 20.0;

	private boolean holding;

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

	/**
	 * The five cells a station watches: the rail straight above it and the four
	 * horizontal neighbours at its own height (a station let into the side of a
	 * platform).
	 */
	private static AABB[] catchCells(BlockPos station) {
		AABB[] cells = new AABB[5];
		cells[0] = cellAt(station.above());
		int i = 1;
		for (Direction dir : Direction.Plane.HORIZONTAL) {
			cells[i++] = cellAt(station.relative(dir));
		}
		return cells;
	}

	/** A single block cell, made 1 block taller so a cart riding on it counts. */
	private static AABB cellAt(BlockPos pos) {
		return new AABB(pos.getX(), pos.getY(), pos.getZ(),
				pos.getX() + 1.0, pos.getY() + 1.0, pos.getZ() + 1.0);
	}

	/**
	 * @return the cell this cart occupies or swept through during the last tick,
	 *         or {@code -1} for a miss.
	 */
	private static int hitCell(AABB[] cells, AbstractMinecart cart) {
		Vec3 v = cart.getDeltaMovement();
		// Where the cart is now, expanded backwards over the ground it covered.
		AABB swept = cart.getBoundingBox().expandTowards(-v.x, -v.y, -v.z);
		for (int i = 0; i < cells.length; i++) {
			if (swept.intersects(cells[i])) {
				return i;
			}
		}
		return -1;
	}

	public static void serverTick(Level level, BlockPos pos, BlockState state, StationBlockEntity station) {
		boolean powered = state.getValue(StationBlock.POWERED);

		AABB[] cells = catchCells(pos);
		AABB search = new AABB(
				pos.getX() - 1.0, pos.getY(), pos.getZ() - 1.0,
				pos.getX() + 2.0, pos.getY() + 2.0, pos.getZ() + 2.0).inflate(MAX_CATCH_SWEEP);
		List<AbstractMinecart> carts = level.getEntitiesOfClass(AbstractMinecart.class, search,
				cart -> hitCell(cells, cart) >= 0);

		boolean nowHolding = false;
		if (!carts.isEmpty()) {
			if (powered) {
				Direction facing = state.getValue(StationBlock.FACING);
				for (AbstractMinecart cart : carts) {
					Vec3 v = cart.getDeltaMovement();
					cart.setDeltaMovement(facing.getStepX() * LAUNCH_SPEED, v.y, facing.getStepZ() * LAUNCH_SPEED);
					cart.hurtMarked = true;
				}
			} else {
				for (AbstractMinecart cart : carts) {
					int cell = hitCell(cells, cart);
					AABB target = cells[cell < 0 ? 0 : cell];
					Vec3 v = cart.getDeltaMovement();
					// A cart that tunnelled past this tick has to be pulled back
					// onto the platform, otherwise "stop" would mean "stop 8
					// blocks further down the line".
					if (!cart.getBoundingBox().intersects(target)) {
						cart.setPos(target.getCenter().x, target.minY + 0.0625, target.getCenter().z);
					}
					if (v.x != 0.0 || v.z != 0.0) {
						cart.setDeltaMovement(0.0, v.y, 0.0);
						cart.hurtMarked = true;
					}
					nowHolding = true;
				}
			}
		}

		if (nowHolding != station.holding) {
			station.holding = nowHolding;
			station.setChanged();
			level.updateNeighbourForOutputSignal(pos, state.getBlock());
		}
	}
}
