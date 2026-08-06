package com.crazymotives.utility;

import net.minecraft.core.BlockPos;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.vehicle.minecart.AbstractMinecart;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.PoweredRailBlock;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.RailShape;
import net.minecraft.world.phys.Vec3;

/**
 * A rail that applies a strong forward impulse to minecarts when
 * redstone-powered. The boost is ~0.2 blocks/tick, about 3&times; stronger
 * than a vanilla powered rail, but it does not raise the cart's maximum
 * speed.
 */
public class BoosterRailBlock extends PoweredRailBlock {

	/** Impulse applied per tick while powered, in blocks/tick. */
	private static final double BOOST_AMOUNT = 0.2;

	public BoosterRailBlock(Properties properties) {
		super(properties);
	}

	// Note: entityInside does not override a super method in MC 26.2;
	// it is called manually by a mixin or scheduled tick.
	protected void entityInside(BlockState state, Level level, BlockPos pos, Entity entity) {
		if (level.isClientSide()) {
			return;
		}
		if (!state.getValue(POWERED)) {
			return;
		}
		if (!(entity instanceof AbstractMinecart cart)) {
			return;
		}

		Vec3 velocity = cart.getDeltaMovement();
		double hSpeed = Math.sqrt(velocity.x * velocity.x + velocity.z * velocity.z);

		Vec3 direction;
		if (hSpeed > 0.001) {
			// Boost in the direction the cart is already moving.
			direction = new Vec3(velocity.x / hSpeed, 0.0, velocity.z / hSpeed);
		} else {
			// Cart is nearly stationary - push it along the rail shape.
			direction = directionFromShape(state.getValue(SHAPE));
		}

		cart.setDeltaMovement(
				velocity.x + direction.x * BOOST_AMOUNT,
				velocity.y,
				velocity.z + direction.z * BOOST_AMOUNT);
	}

	/** Returns a unit vector pointing "forward" for the given rail shape. */
	private static Vec3 directionFromShape(RailShape shape) {
		return switch (shape) {
			case NORTH_SOUTH -> new Vec3(0.0, 0.0, 1.0);
			case EAST_WEST -> new Vec3(1.0, 0.0, 0.0);
			case ASCENDING_EAST -> new Vec3(1.0, 0.0, 0.0);
			case ASCENDING_WEST -> new Vec3(-1.0, 0.0, 0.0);
			case ASCENDING_NORTH -> new Vec3(0.0, 0.0, -1.0);
			case ASCENDING_SOUTH -> new Vec3(0.0, 0.0, 1.0);
			default -> new Vec3(0.0, 0.0, 1.0);
		};
	}
}
