package com.crazymotives.utility;

import net.minecraft.core.BlockPos;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.vehicle.minecart.AbstractMinecart;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.PoweredRailBlock;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.Vec3;

/**
 * A rail that aggressively decelerates minecarts when redstone-powered.
 * While powered, horizontal velocity is halved each tick; at very low
 * speed the cart is brought to a complete stop.
 */
public class BrakeRailBlock extends PoweredRailBlock {

	public BrakeRailBlock(Properties properties) {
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

		if (hSpeed < 0.01) {
			// Bring the cart to a complete horizontal stop.
			cart.setDeltaMovement(0.0, velocity.y, 0.0);
		} else {
			// Scrub half the horizontal speed every tick.
			cart.setDeltaMovement(velocity.x * 0.5, velocity.y, velocity.z * 0.5);
		}
	}
}
