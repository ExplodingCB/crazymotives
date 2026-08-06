package com.crazymotives.rails;

import com.crazymotives.speed.SpeedRail;
import net.minecraft.core.BlockPos;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.RailBlock;
import net.minecraft.world.level.block.state.BlockBehaviour;
import net.minecraft.world.level.block.state.BlockState;

/**
 * An early-game rail: crafted from planks and a stick, so it is available long
 * before iron. Carts run noticeably slower on it than on an iron rail.
 */
public class WoodenRailBlock extends RailBlock implements SpeedRail {

	/** Carts cap out at 60% of what they would manage on a normal rail. */
	public static final double SPEED_MULTIPLIER = 0.6;

	public WoodenRailBlock(BlockBehaviour.Properties properties) {
		super(properties);
	}

	@Override
	public double railSpeedMultiplier(Level level, BlockPos pos, BlockState state) {
		return SPEED_MULTIPLIER;
	}
}
