package com.crazymotives.utility;

import com.mojang.serialization.MapCodec;
import net.minecraft.core.BlockPos;
import net.minecraft.world.level.block.BaseEntityBlock;
import net.minecraft.world.level.block.RenderShape;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;

/**
 * A chunk-loader tower. While placed, it keeps a {2&times;RADIUS+1}&sup2;
 * area of chunks force-loaded so that high-speed minecart traffic can
 * flow through unloaded territory.
 *
 * <p>The tower is always active; redstone is not required.
 * Chunk tickets are released when the block is broken or its containing
 * chunk unloads (both trigger {@link BlockEntity#setRemoved()}).
 */
public class SignalTowerBlock extends BaseEntityBlock {

	public static final MapCodec<SignalTowerBlock> CODEC = simpleCodec(SignalTowerBlock::new);

	public SignalTowerBlock(Properties properties) {
		super(properties);
	}

	@Override
	protected MapCodec<? extends BaseEntityBlock> codec() {
		return CODEC;
	}

	@Override
	public BlockEntity newBlockEntity(BlockPos pos, BlockState state) {
		return new SignalTowerBlockEntity(pos, state);
	}

	@Override
	protected RenderShape getRenderShape(BlockState state) {
		return RenderShape.MODEL;
	}
}
