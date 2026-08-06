package com.crazymotives.rails;

import com.crazymotives.speed.SpeedRail;
import net.minecraft.core.BlockPos;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.PoweredRailBlock;
import net.minecraft.world.level.block.state.BlockBehaviour;
import net.minecraft.world.level.block.state.BlockState;

/**
 * A copper powered rail: the early-game answer to the gold powered rail. It
 * boosts carts exactly like a powered rail (see HighSpeedRailBlock
 * #isPoweredRailLike, which teaches vanilla's hardcoded identity checks about
 * our rails), but holds them to a lower top speed.
 */
public class CopperPoweredRailBlock extends PoweredRailBlock implements SpeedRail {

	/** Slower than gold: 80% of a normal rail's ceiling. */
	public static final double SPEED_MULTIPLIER = 0.8;

	public CopperPoweredRailBlock(BlockBehaviour.Properties properties) {
		super(properties);
	}

	@Override
	public double railSpeedMultiplier(Level level, BlockPos pos, BlockState state) {
		return SPEED_MULTIPLIER;
	}
}
