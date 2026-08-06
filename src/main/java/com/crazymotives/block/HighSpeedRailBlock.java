package com.crazymotives.block;

import net.minecraft.core.BlockPos;
import net.minecraft.world.entity.vehicle.minecart.AbstractMinecart;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.PoweredRailBlock;
import net.minecraft.world.level.block.state.BlockBehaviour;
import net.minecraft.world.level.block.state.BlockState;

/**
 * A high-speed rail. Mechanically it is an ordinary powered rail (redstone
 * powered, boosts carts while powered, brakes them while unpowered, connects
 * to every other rail and can be placed on any solid block), but minecarts
 * running on it are allowed to travel at 20x the normal top speed.
 *
 * <p>The speed itself is applied in {@code GoldenMinecart#getMaxSpeed} and in
 * the {@code AbstractMinecartSpeedMixin}; both use
 * {@link #isOnHighSpeedRail(AbstractMinecart, Level)}.
 */
public class HighSpeedRailBlock extends PoweredRailBlock {

	/** Speed multiplier applied to any minecart travelling on this rail. */
	public static final double SPEED_MULTIPLIER = 20.0;

	public HighSpeedRailBlock(BlockBehaviour.Properties properties) {
		super(properties);
	}

	/**
	 * Vanilla decides "is this a powered rail?" with a hard {@code state.is(Blocks.POWERED_RAIL)}
	 * identity check, so a custom rail class would neither boost nor brake carts.
	 * The minecart mixins route those checks through here.
	 *
	 * @return {@code true} if the state is the queried block, or if the code asked
	 *         for a powered rail and this is a high-speed rail.
	 */
	public static boolean isPoweredRailLike(BlockState state, Object block) {
		// The parameter is Object because the mixins redirect the erased
		// TypedInstance#is(T) call, whose descriptor takes Object.
		return state.is((Block) block)
				|| (block == Blocks.POWERED_RAIL && state.is(ModBlocks.HIGH_SPEED_RAIL));
	}

	/**
	 * @return {@code true} when the given minecart currently rides a high-speed rail.
	 */
	public static boolean isOnHighSpeedRail(AbstractMinecart cart, Level level) {
		if (level == null) {
			return false;
		}

		// The regular lookup: this is the very block the minecart behavior uses
		// itself, so it matches whatever rail the cart is being moved along.
		BlockState state = level.getBlockState(cart.getCurrentBlockPosOrRailBelow());
		if (state.is(ModBlocks.HIGH_SPEED_RAIL)) {
			return true;
		}

		// Fallback for the moment a cart is a hair above the rail (slopes, the
		// first tick after being placed, ...).
		BlockState below = level.getBlockState(
				BlockPos.containing(cart.getX(), cart.getY() - 1.0, cart.getZ()));
		return below.is(ModBlocks.HIGH_SPEED_RAIL);
	}
}
